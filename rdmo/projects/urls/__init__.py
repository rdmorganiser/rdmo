from django.urls import re_path

from ..views import IntegrationWebhookView, ProjectDetailView, ProjectJoinView, ProjectsView

urlpatterns = [
    re_path(
        r'^$',
        ProjectsView.as_view(),
        name='projects',
    ),
    re_path(
        r'^imports/$',
        ProjectsView.as_view(),
        name='projects_imports',
    ),
    re_path(
        r'^imports/(?P<import_key>[\w-]+)/$',
        ProjectsView.as_view(),
        name='projects_import',
    ),
    re_path(
        r'^join/(?P<token>.+)/$',
        ProjectJoinView.as_view(),
        name='project_join',
    ),
    re_path(
        r'^(?P<project_id>[0-9]+)/integrations/(?P<pk>[0-9]+)/webhook/$',
        IntegrationWebhookView.as_view(),
        name='integration_webhook',
    ),
    re_path(
        r'^(?P<pk>[0-9]+)/transfer/exports/(?P<export_key>[\w-]+)/$', ProjectDetailView.as_view(), name='project_export'
    ),
    re_path(
        r'^(?P<pk>[0-9]+)/snapshots/(?P<snapshot_id>[0-9]+)/exports/(?P<export_key>[\w-]+)/$',
        ProjectDetailView.as_view(),
        name='project_snapshot_export',
    ),
    re_path(
        r'^(?P<pk>[0-9]+)/transfer/imports/(?P<import_key>[\w-]+)/$', ProjectDetailView.as_view(), name='project_import'
    ),
    # ProjectDetailView needs to come last, since it catches all routes
    re_path(
        r'^(?P<pk>[0-9]+)/',
        ProjectDetailView.as_view(),
        name='project',
    ),
]
