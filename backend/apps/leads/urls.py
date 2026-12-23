import csv
import io
from rest_framework import decorators, serializers, views, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter
from django.urls import include, path

from apps.audit.services import log_audit
from apps.leads.models import BuyingSignal, Company, CompanyResearch, Contact, Lead, LeadScore, SuppressionRecord
from apps.leads.services import ingest_lead, score_lead
from apps.leads.web_research import run_company_web_research


class BuyingSignalSerializer(serializers.ModelSerializer):
    class Meta:
        model = BuyingSignal
        fields = ["id", "signal_type", "summary", "evidence", "strength", "detected_at"]


class CompanySerializer(serializers.ModelSerializer):
    buying_signals = BuyingSignalSerializer(many=True, read_only=True)

    class Meta:
        model = Company
        fields = [
            "id", "name", "domain", "industry", "employee_count", "location",
            "description", "is_fictional", "is_paused_for_human", "paused_reason",
            "buying_signals", "created_at",
        ]


class ContactSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    company_name = serializers.CharField(source="company.name", read_only=True)

    class Meta:
        model = Contact
        fields = [
            "id", "company", "company_name", "first_name", "last_name", "full_name",
            "email", "job_title", "linkedin_url", "phone", "sequence_paused",
            "pause_reason", "is_fictional",
        ]


class LeadScoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadScore
        fields = [
            "industry_fit", "company_size_fit", "job_title_relevance",
            "pain_point_relevance", "buying_signal_strength", "total_score",
            "breakdown_notes", "scored_at",
        ]


class LeadSerializer(serializers.ModelSerializer):
    company = CompanySerializer(read_only=True)
    contact = ContactSerializer(read_only=True)
    score_detail = LeadScoreSerializer(read_only=True)

    class Meta:
        model = Lead
        fields = [
            "id", "company", "contact", "icp", "source", "status", "score",
            "explanation", "pain_point", "is_duplicate", "score_detail",
            "created_at", "updated_at",
        ]


class SuppressionRecordSerializer(serializers.ModelSerializer):
    reason_display = serializers.CharField(source="get_reason_display", read_only=True)

    class Meta:
        model = SuppressionRecord
        fields = ["id", "email", "domain", "company_name", "reason", "reason_display", "notes", "is_active", "created_at"]


class LeadViewSet(viewsets.ModelViewSet):
    serializer_class = LeadSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        qs = Lead.objects.filter(workspace=self.request.user.workspace).select_related(
            "company", "contact", "score_detail"
        ).prefetch_related("company__buying_signals")
        status_f = self.request.query_params.get("status")
        source_f = self.request.query_params.get("source")
        q = self.request.query_params.get("q")
        if status_f:
            qs = qs.filter(status=status_f)
        if source_f:
            qs = qs.filter(source=source_f)
        if q:
            qs = qs.filter(company__name__icontains=q) | qs.filter(contact__email__icontains=q) | qs.filter(contact__first_name__icontains=q)
        return qs

    def create(self, request, *args, **kwargs):
        d = request.data
        lead, created, msg = ingest_lead(
            request.user.workspace,
            company_name=d.get("company_name", "Fictional Corp"),
            domain=d.get("domain", "fictional.example"),
            industry=d.get("industry", "SaaS"),
            employee_count=int(d.get("employee_count", 100)),
            location=d.get("location", ""),
            first_name=d.get("first_name", "Alex"),
            last_name=d.get("last_name", "Buyer"),
            email=d.get("email", ""),
            job_title=d.get("job_title", "Head of Talent"),
            linkedin_url=d.get("linkedin_url", ""),
            phone=d.get("phone", ""),
            source=d.get("source", Lead.Source.MANUAL),
            pain_point=d.get("pain_point", ""),
            buying_signal_summary=d.get("buying_signal", ""),
            actor=request.user,
        )
        return Response({"lead": LeadSerializer(lead).data, "created": created, "message": msg}, status=201 if created else 200)

    @decorators.action(detail=True, methods=["post"])
    def rescore(self, request, pk=None):
        lead = self.get_object()
        score_lead(lead)
        lead.refresh_from_db()
        return Response(LeadSerializer(lead).data)

    @decorators.action(detail=False, methods=["post"], url_path="import-csv")
    def import_csv(self, request):
        csv_text = request.data.get("csv_text", "")
        if not csv_text and "file" in request.FILES:
            csv_text = request.FILES["file"].read().decode("utf-8")
        if not csv_text:
            return Response({"detail": "Provide csv_text or upload a CSV file."}, status=400)
        reader = csv.DictReader(io.StringIO(csv_text))
        created, duplicates = 0, 0
        for row in reader:
            if not row.get("email"):
                continue
            _, is_new, _ = ingest_lead(
                request.user.workspace,
                company_name=row.get("company_name", "Imported Corp"),
                domain=row.get("domain", row["email"].split("@")[-1]),
                industry=row.get("industry", "SaaS"),
                employee_count=int(row.get("employee_count") or 100),
                first_name=row.get("first_name", "Contact"),
                last_name=row.get("last_name", ""),
                email=row["email"],
                job_title=row.get("job_title", "Manager"),
                source=Lead.Source.CSV_IMPORT,
                pain_point=row.get("pain_point", ""),
                buying_signal_summary=row.get("buying_signal", ""),
                actor=request.user,
            )
            if is_new:
                created += 1
            else:
                duplicates += 1
        return Response({"created": created, "duplicates": duplicates})


class SuppressionViewSet(viewsets.ModelViewSet):
    serializer_class = SuppressionRecordSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return SuppressionRecord.objects.filter(workspace=self.request.user.workspace)

    def perform_create(self, serializer):
        rec = serializer.save(workspace=self.request.user.workspace)
        log_audit(
            self.request.user.workspace, "SUPPRESSION_ADDED", "SuppressionRecord",
            f"Added to Do Not Contact list ({rec.get_reason_display()}): {rec.email or rec.domain or rec.company_name}",
            actor=self.request.user, entity_id=str(rec.id),
        )


class ContactsListView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        contacts = Contact.objects.filter(workspace=request.user.workspace).select_related("company")
        return Response(ContactSerializer(contacts, many=True).data)


class CompanyResearchSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True)
    domain = serializers.CharField(source="company.domain", read_only=True)

    class Meta:
        model = CompanyResearch
        fields = [
            "id", "company", "company_name", "domain", "query", "provider",
            "summary", "sources", "extracted_facts", "prompt_injection_detected",
            "injection_notes", "llm_model_used", "researched_at",
        ]


class LeadResearchView(views.APIView):
    """GET all web research records; POST runs real web research for a company/lead."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        items = CompanyResearch.objects.filter(workspace=request.user.workspace).select_related("company")[:50]
        return Response(CompanyResearchSerializer(items, many=True).data)

    def post(self, request):
        lead_id = request.data.get("lead_id")
        company_name = (request.data.get("company_name") or "").strip()
        domain = (request.data.get("domain") or "").strip()
        if lead_id:
            lead = Lead.objects.filter(workspace=request.user.workspace, pk=lead_id).select_related("company").first()
            if not lead:
                return Response({"detail": "Lead not found."}, status=404)
            company = lead.company
        elif company_name:
            norm_domain = domain.lower() or f"{company_name.lower().replace(' ', '')}.example"
            company, _ = Company.objects.get_or_create(
                workspace=request.user.workspace,
                domain=norm_domain,
                defaults={"name": company_name, "is_fictional": False},
            )
        else:
            return Response({"detail": "Provide lead_id or company_name."}, status=400)

        result = run_company_web_research(company.name, company.domain)
        rec = CompanyResearch.objects.create(
            workspace=request.user.workspace,
            company=company,
            query=result.query,
            provider=result.provider,
            summary=result.summary,
            sources=result.sources,
            extracted_facts=result.extracted_facts,
            prompt_injection_detected=result.prompt_injection_detected,
            injection_notes=result.injection_notes,
            llm_model_used=result.llm_model_used,
        )
        log_audit(
            request.user.workspace,
            "WEB_RESEARCH_COMPLETED",
            "CompanyResearch",
            f"Researched '{company.name}' via {result.provider} ({len(result.sources)} source(s); injection_detected={result.prompt_injection_detected}).",
            actor=request.user,
            entity_id=str(rec.id),
        )
        return Response(CompanyResearchSerializer(rec).data, status=201)


router = DefaultRouter()
router.register("leads", LeadViewSet, basename="leads")
router.register("suppression", SuppressionViewSet, basename="suppression")

urlpatterns = [
    path("leads/research/", LeadResearchView.as_view(), name="leads-research"),
    path("contacts/", ContactsListView.as_view(), name="contacts-list"),
    path("", include(router.urls)),
]
