from django.db import models

from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from django_filters.rest_framework import DjangoFilterBackend

from rdmo.core.exports import XMLResponse
from rdmo.core.filters import SearchFilter
from rdmo.core.permissions import HasModelPermission, HasObjectPermission
from rdmo.core.utils import render_to_format
from rdmo.management.viewsets import ElementToggleCurrentSiteViewSetMixin

from .models import View
from .renderers import ViewRenderer
from .serializers.export import ViewExportSerializer
from .serializers.v1 import ViewIndexSerializer, ViewSerializer


class ViewViewSet(ElementToggleCurrentSiteViewSetMixin, ModelViewSet):
    permission_classes = (HasModelPermission | HasObjectPermission,)
    serializer_class = ViewSerializer

    filter_backends = (SearchFilter, DjangoFilterBackend)
    search_fields = ('uri', 'title')
    filterset_fields = (
        'uri',
        'uri_prefix',
        'uri_path',
        'comment',
        'sites',
        'editors',
    )

    def get_queryset(self):
        queryset = View.objects.all().order_by('uri')
        if self.action in ['index']:
            return queryset
        else:
            return queryset.prefetch_related(
                'catalogs',
                'sites',
                'editors',
                'groups',
            ).annotate(
                projects_count=models.Count('projects'),
            )

    @action(detail=False)
    def index(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = ViewIndexSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, url_path='export(?:/(?P<export_format>[a-z]+))?')
    def export(self, request, export_format='xml'):
        queryset = self.filter_queryset(self.get_queryset())
        if export_format == 'xml':
            serializer = ViewExportSerializer(queryset, many=True)
            xml = ViewRenderer().render(serializer.data)
            return XMLResponse(xml, name='views')
        else:
            return render_to_format(
                self.request,
                export_format,
                'views',
                'views/export/views.html',
                {
                    'views': queryset,
                },
            )

    @action(detail=True, url_path=r'export(?:/(?P<export_format>[a-z]+))?')
    def detail_export(self, request, pk=None, export_format='xml'):
        instance = self.get_object()
        if export_format == 'xml':
            serializer = ViewExportSerializer(instance)
            xml = ViewRenderer().render([serializer.data])
            return XMLResponse(xml, name=instance.uri_path)
        else:
            return render_to_format(
                self.request,
                export_format,
                instance.uri_path,
                'views/export/views.html',
                {
                    'views': [instance],
                },
            )
