from rest_framework import serializers

from rdmo.core.serializers import (
    ElementModelSerializerMixin,
    ElementWarningSerializerMixin,
    MarkdownSerializerMixin,
    ReadOnlyObjectPermissionSerializerMixin,
    TranslationSerializerMixin,
)

from ..models import Task
from ..signals import batch_task_sync
from ..validators import TaskLockedValidator, TaskUniqueURIValidator


class TaskSerializer(TranslationSerializerMixin, ElementModelSerializerMixin,
                     ElementWarningSerializerMixin, ReadOnlyObjectPermissionSerializerMixin,
                     MarkdownSerializerMixin, serializers.ModelSerializer):

    markdown_fields = ('title', 'text')

    model = serializers.SerializerMethodField()

    task_type_display = serializers.CharField(source='get_task_type_display', read_only=True)
    task_area_display = serializers.CharField(source='get_task_area_display', read_only=True)

    warning = serializers.SerializerMethodField()
    read_only = serializers.SerializerMethodField()

    condition_uris = serializers.SerializerMethodField()

    projects_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Task
        fields = (
            'id',
            'model',
            'uri',
            'uri_prefix',
            'uri_path',
            'comment',
            'locked',
            'order',
            'available',
            'catalogs',
            'sites',
            'editors',
            'groups',
            'task_type',
            'task_type_display',
            'task_area',
            'task_area_display',
            'start_attribute',
            'end_attribute',
            'days_before',
            'days_after',
            'conditions',
            'title',
            'text',
            'warning',
            'read_only',
            'condition_uris',
            'projects_count',
            'is_sendable'
        )
        trans_fields = (
            'title',
            'text'
        )
        extra_kwargs = {
            'uri_path': {'required': True}
        }
        validators = (
            TaskUniqueURIValidator(),
            TaskLockedValidator()
        )
        warning_fields = (
            'title',
        )

    def create(self, validated_data):
        with batch_task_sync():
            return super().create(validated_data)

    def update(self, instance, validated_data):
        with batch_task_sync():
            return super().update(instance, validated_data)

    def get_condition_uris(self, obj) -> list[str]:
        return [condition.uri for condition in obj.conditions.all()]


class TaskIndexSerializer(ElementModelSerializerMixin, serializers.ModelSerializer):

    model = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = (
            'id',
            'model',
            'uri'
        )
