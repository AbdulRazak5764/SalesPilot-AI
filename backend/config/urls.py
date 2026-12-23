from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    # OpenAPI / Swagger
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    # API modules
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.business.urls")),
    path("api/", include("apps.icp.urls")),
    path("api/", include("apps.leads.urls")),
    path("api/", include("apps.campaigns.urls")),
    path("api/", include("apps.communications.urls")),
    path("api/", include("apps.conversations.urls")),
    path("api/", include("apps.pipeline.urls")),
    path("api/", include("apps.agents.urls")),
    path("api/", include("apps.simulation.urls")),
    path("api/", include("apps.analytics.urls")),
    path("api/", include("apps.audit.urls")),
    # Enterprise Django Templates Web UI (HTML5 + CSS3 + Vanilla JS)
    path("", include("apps.web.urls")),
]
