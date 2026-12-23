from rest_framework import serializers, views, viewsets
from rest_framework.permissions import BasePermission, IsAuthenticated, SAFE_METHODS
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter
from django.urls import include, path

from apps.accounts.models import User
from apps.audit.services import log_audit
from apps.business.models import BusinessProfile, KnowledgeFact, KnowledgeSource


class OwnerWriteOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or request.user.role == User.Role.OWNER


class BusinessProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessProfile
        fields = [
            "id", "name", "website", "tagline", "description", "industry",
            "target_region", "value_proposition", "is_fictional", "updated_at",
        ]


class KnowledgeSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeSource
        fields = ["id", "title", "source_type", "url", "content", "is_approved", "created_at"]


class KnowledgeFactSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeFact
        fields = ["id", "source", "fact_code", "category", "statement", "keywords", "is_approved", "created_at"]


class BusinessProfileView(views.APIView):
    permission_classes = [IsAuthenticated, OwnerWriteOnly]

    def get(self, request):
        profile = BusinessProfile.objects.filter(workspace=request.user.workspace).first()
        if not profile:
            return Response({})
        return Response(BusinessProfileSerializer(profile).data)

    def put(self, request):
        profile, _ = BusinessProfile.objects.get_or_create(
            workspace=request.user.workspace,
            defaults={"name": "HireFlow AI", "description": "Fictional recruitment workflow automation software."},
        )
        ser = BusinessProfileSerializer(profile, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        log_audit(request.user.workspace, "BUSINESS_UPDATED", "BusinessProfile", f"Updated business profile: {profile.name}.", actor=request.user)
        return Response(ser.data)

    def patch(self, request):
        return self.put(request)


class KnowledgeSourceViewSet(viewsets.ModelViewSet):
    serializer_class = KnowledgeSourceSerializer
    permission_classes = [IsAuthenticated, OwnerWriteOnly]

    def get_queryset(self):
        return KnowledgeSource.objects.filter(workspace=self.request.user.workspace)

    def perform_create(self, serializer):
        serializer.save(workspace=self.request.user.workspace)


class KnowledgeFactViewSet(viewsets.ModelViewSet):
    serializer_class = KnowledgeFactSerializer
    permission_classes = [IsAuthenticated, OwnerWriteOnly]

    def get_queryset(self):
        return KnowledgeFact.objects.filter(workspace=self.request.user.workspace)

    def perform_create(self, serializer):
        fact = serializer.save(workspace=self.request.user.workspace)
        log_audit(
            self.request.user.workspace, "KNOWLEDGE_FACT_ADDED", "KnowledgeFact",
            f"Added approved fact {fact.fact_code}: {fact.statement[:80]}",
            actor=self.request.user, entity_id=str(fact.id),
        )


router = DefaultRouter()
router.register("knowledge/sources", KnowledgeSourceViewSet, basename="knowledge-sources")
router.register("knowledge/facts", KnowledgeFactViewSet, basename="knowledge-facts")

urlpatterns = [
    path("business/", BusinessProfileView.as_view(), name="business-profile"),
    path("", include(router.urls)),
]
