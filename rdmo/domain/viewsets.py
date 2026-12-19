from django.db import models

from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from django_filters.rest_framework import DjangoFilterBackend

from rdmo.core.exports import XMLResponse
from rdmo.core.filters import SearchFilter
from rdmo.core.permissions import HasModelPermission, HasObjectPermission
from rdmo.core.utils import render_to_csv, render_to_format

from .models import Attribute
from .renderers import AttributeRenderer
from .serializers.export import AttributeExportSerializer
from .serializers.v1 import (
    AttributeIndexSerializer,
    AttributeListSerializer,
    AttributeNestedSerializer,
    AttributeSerializer,
)


class AttributeViewSet(ModelViewSet):
    permission_classes = (HasModelPermission | HasObjectPermission,)

    filter_backends = (SearchFilter, DjangoFilterBackend)
    search_fields = ('uri',)
    filterset_fields = (
        'uri',
        'uri_prefix',
        'path',
        'key',
        'parent',
    )

    def get_queryset(self):
        queryset = Attribute.objects.all().order_by('path')
        if self.action in ('index', 'nested'):
            return queryset
        elif self.action in ('export', 'detail_export'):
            return queryset.select_related('parent')
        else:
            return (
                queryset.annotate(
                    values_count=models.Count('values'),
                )
                .annotate(
                    projects_count=models.Count('values__project', distinct=True),
                )
                .prefetch_related(
                    'conditions',
                    'pages',
                    'questionsets',
                    'questions',
                    'tasks_as_start',
                    'tasks_as_end',
                    'editors',
                )
            )

    def get_serializer_class(self):
        return AttributeListSerializer if self.action == 'list' else AttributeSerializer

    @action(detail=False)
    def index(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = AttributeIndexSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True)
    def nested(self, request, pk):
        serializer = AttributeNestedSerializer(self.get_object(), context={'request': request})
        return Response(serializer.data)

    @action(detail=False, url_path='export(?:/(?P<export_format>[a-z]+))?')
    def export(self, request, export_format='xml'):
        queryset = self.filter_queryset(self.get_queryset())
        if export_format == 'xml':
            attributes = list(queryset)
            serializer = AttributeExportSerializer(
                queryset,
                many=True,
                context=self.get_export_serializer_context(attributes),
            )
            xml = AttributeRenderer().render(serializer.data)
            return XMLResponse(xml, name='attributes')
        elif export_format[:3] == 'csv':
            rows = [(attribute.key, attribute.comment, attribute.uri) for attribute in queryset]
            delimiter = ',' if export_format == 'csvcomma' else ';'
            return render_to_csv('domain', rows, delimiter)
        else:
            return render_to_format(
                self.request,
                export_format,
                'domain',
                'domain/export/attributes.html',
                {
                    'attributes': queryset,
                },
            )

    @action(detail=True, url_path='export(?:/(?P<export_format>[a-z]+))?')
    def detail_export(self, request, pk=None, export_format='xml'):
        instance = self.get_object()
        attributes = instance.get_descendants(include_self=True)
        if export_format == 'xml':
            serializer = AttributeExportSerializer(
                attributes,
                many=True,
                include_parent=False,
                context=self.get_export_serializer_context(attributes, parent=instance.parent),
            )
            xml = AttributeRenderer().render(serializer.data)
            return XMLResponse(xml, name=instance.key)
        elif export_format[:3] == 'csv':
            rows = [(attribute.key, attribute.comment, attribute.uri) for attribute in attributes]
            delimiter = ',' if export_format == 'csvcomma' else ';'
            return render_to_csv('domain', rows, delimiter)
        else:
            return render_to_format(
                self.request,
                export_format,
                instance.key,
                'domain/export/attributes.html',
                {
                    'attributes': attributes,
                },
            )

    def get_export_serializer_context(self, attributes, parent=None):
        attribute_list = [parent, *attributes] if parent else attributes

        return {
            'attribute_map': {attribute.pk: attribute for attribute in attribute_list},
        }
