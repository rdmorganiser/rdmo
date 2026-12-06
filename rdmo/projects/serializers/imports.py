from django.db.models.manager import BaseManager

from rest_framework import serializers

from rdmo.domain.models import Attribute
from rdmo.options.models import Option
from rdmo.questions.models import Catalog, Question

from ..models import Project, Snapshot, Value
from ..utils import get_value_display


class ImportListSerializer(serializers.ListSerializer):
    def to_representation(self, data):
        # the import plugins create unsaved instances, which cannot use their related managers,
        # instead the related objects are stored in private attributes, e.g. project._values,
        # which are used here as a fallback for the manager
        if isinstance(data, BaseManager) and data.instance.pk is None:
            data = getattr(data.instance, f'_{self.field_name}', [])
        return super().to_representation(data)


class ProjectCatalogSerializer(serializers.ModelSerializer):
    class Meta:
        model = Catalog
        fields = (
            'id',
            'uri',
            'title',
            'help',
        )


class ProjectAttributeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attribute
        fields = (
            'id',
            'uri',
            'key',
            'path',
        )


class ProjectOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Option
        fields = (
            'id',
            'uri',
        )


class ProjectQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = (
            'id',
            'uri',
            'text',
        )


class ProjectCurrentValueSerializer(serializers.ModelSerializer):
    option = ProjectOptionSerializer()
    value_display = serializers.SerializerMethodField()

    class Meta:
        model = Value
        fields = (
            'id',
            'set_prefix',
            'set_index',
            'set_collection',
            'collection_index',
            'text',
            'option',
            'external_id',
            'file_name',
            'value_type',
            'unit',
            'value_display',
            'created',
            'updated',
        )

    def get_value_display(self, obj):
        return get_value_display(obj, obj.file_name, obj.file)


class ProjectValueSerializer(serializers.ModelSerializer):
    file_name = serializers.CharField(source='_file_name', read_only=True, default=None)
    current = ProjectCurrentValueSerializer(source='_current', read_only=True, default=None)
    question = ProjectQuestionSerializer(source='_question', read_only=True, default=None)
    attribute = ProjectAttributeSerializer()
    option = ProjectOptionSerializer()
    value_display = serializers.SerializerMethodField()
    changed = serializers.BooleanField(source='_changed', read_only=True, default=True)
    warnings = serializers.DictField(source='_warnings', read_only=True, default=dict)
    errors = serializers.DictField(source='_errors', read_only=True, default=dict)

    class Meta:
        model = Value
        list_serializer_class = ImportListSerializer
        fields = (
            'attribute',
            'set_prefix',
            'set_index',
            'set_collection',
            'collection_index',
            'text',
            'option',
            'external_id',
            'file_name',
            'value_type',
            'unit',
            'value_display',
            'created',
            'updated',
            'question',
            'current',
            'changed',
            'warnings',
            'errors',
        )

    def get_value_display(self, obj):
        file_name = getattr(obj, '_file_name', None) or ''
        file = getattr(obj, '_file', None)
        return get_value_display(obj, file_name, file)


class ProjectCurrentSnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = Snapshot
        fields = (
            'id',
            'title',
            'description',
        )


class ProjectSnapshotSerializer(serializers.ModelSerializer):
    values = ProjectValueSerializer(many=True)
    current = ProjectCurrentSnapshotSerializer(source='_current', read_only=True, default=None)
    changed = serializers.SerializerMethodField()
    warnings = serializers.DictField(source='_warnings', read_only=True, default=dict)
    errors = serializers.DictField(source='_errors', read_only=True, default=dict)

    class Meta:
        model = Snapshot
        list_serializer_class = ImportListSerializer
        fields = (
            'title',
            'description',
            'created',
            'updated',
            'values',
            'current',
            'changed',
            'warnings',
            'errors',
        )

    def get_changed(self, obj):
        return getattr(obj, '_changed', {'title': True, 'description': True})


class ProjectCurrentSerializer(serializers.ModelSerializer):
    catalog = ProjectCatalogSerializer()

    class Meta:
        model = Project
        fields = (
            'id',
            'title',
            'description',
            'catalog',
        )


class ProjectSerializer(serializers.ModelSerializer):
    catalog = ProjectCatalogSerializer()
    snapshots = ProjectSnapshotSerializer(many=True)
    values = ProjectValueSerializer(many=True)
    current = ProjectCurrentSerializer(source='_current', read_only=True, default=None)
    changed = serializers.SerializerMethodField()
    warnings = serializers.DictField(source='_warnings', read_only=True, default=dict)
    errors = serializers.DictField(source='_errors', read_only=True, default=dict)

    class Meta:
        model = Project
        fields = (
            'title',
            'description',
            'created',
            'updated',
            'catalog',
            'snapshots',
            'values',
            'current',
            'changed',
            'warnings',
            'errors',
        )

    def get_changed(self, obj):
        return getattr(obj, '_changed', {'title': True, 'description': True, 'catalog': True})
