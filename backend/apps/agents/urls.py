from rest_framework import serializers, views
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.urls import path

from apps.agents.models import AgentExecution
from apps.agents.services import SalesOrchestrator


class AgentExecutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentExecution
        fields = [
            "id", "agent_name", "task", "status", "model_used",
            "input_reference", "output_reference", "error_message",
            "tokens_estimated", "duration_ms", "created_at",
        ]


class AgentListView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        executions = AgentExecution.objects.filter(workspace=request.user.workspace)[:60]
        return Response({
            "agents": [
                {"name": "MarketResearchAgent", "role": "Analyzes business & approved facts to propose ICP", "type": "LLM + Structured JSON"},
                {"name": "LeadDiscoveryAgent", "role": "Discovers fictional ICP-matched companies & contacts", "type": "Provider Adapter"},
                {"name": "LeadScoringAgent", "role": "Deterministic 0–100 score with full breakdown", "type": "Deterministic Python"},
                {"name": "OutreachPersonalizationAgent", "role": "Drafts tailored email, LinkedIn & phone messages", "type": "LLM + No-Invention Guard"},
                {"name": "ReplyIntelligenceAgent", "role": "Classifies replies & routes positive leads to humans", "type": "LLM + Deterministic Rules"},
                {"name": "AnalyticsLearningAgent", "role": "Suggests ICP & messaging improvements for approval", "type": "DB Analytics + Agent"},
            ],
            "executions": AgentExecutionSerializer(executions, many=True).data,
        })


class RunAgentView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, agent_key: str):
        orch = SalesOrchestrator(request.user.workspace)
        try:
            if agent_key == "market-research":
                res = orch.run_market_research()
            elif agent_key == "lead-discovery":
                res = orch.run_discovery_and_scoring(actor=request.user)
            elif agent_key == "lead-scoring":
                from apps.agents.services import LeadScoringAgent
                res = LeadScoringAgent(request.user.workspace).run()
            elif agent_key == "learning":
                res = orch.run_learning_cycle()
            else:
                return Response({"detail": f"Unknown agent key: {agent_key}"}, status=400)
            return Response({"status": "completed", "result": res})
        except Exception as exc:
            return Response({"status": "failed", "detail": str(exc)}, status=400)


urlpatterns = [
    path("agents/", AgentListView.as_view(), name="agents-list"),
    path("agents/run/<str:agent_key>/", RunAgentView.as_view(), name="agents-run"),
]
