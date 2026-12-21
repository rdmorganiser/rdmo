import base64

from rest_framework import serializers

from ..models import Project, Snapshot, Value


class ValueSerializer(serializers.ModelSerializer):
    attribute = serializers.CharField(source='attribute.uri', default=None, read_only=True)
    option = serializers.CharField(source='option.uri', default=None, read_only=True)
    file_content = serializers.SerializerMethodField()

    class Meta:
        model = Value
        fields = (
            'attribute',
            'set_prefix',
            'set_index',
            'set_collection',
            'collection_index',
            'text',
            'option',
            'file_name',
            'file_content',
            'value_type',
            'unit',
            'external_id',
            'disabled',
            'created',
            'updated',
        )

    def get_file_content(self, obj):
        if obj.file:
            try:
                return base64.b64encode(obj.file.read())
            except FileNotFoundError:
                return None  # the file is missing in the storage


class SnapshotSerializer(serializers.ModelSerializer):
    values = serializers.SerializerMethodField()

    catalog = serializers.CharField(source='catalog.uri', default=None, read_only=True)

    class Meta:
        model = Snapshot
        fields = (
            'title',
            'description',
            'catalog',
            'values',
            'created',
            'updated',
        )

    def get_values(self, obj):
        values = Value.objects.filter(project=obj.project, snapshot=obj).select_related('attribute', 'option')
        serializer = ValueSerializer(instance=values, many=True)
        return serializer.data


class ProjectSnapshotSerializer(serializers.ModelSerializer):
    values = serializers.SerializerMethodField()

    class Meta:
        model = Snapshot
        fields = (
            'title',
            'description',
            'values',
            'created',
            'updated',
        )

    def get_values(self, obj):
        values = Value.objects.filter(snapshot=obj).select_related('attribute', 'option')
        serializer = ValueSerializer(instance=values, many=True)
        return serializer.data


class ProjectSerializer(serializers.ModelSerializer):
    snapshots = ProjectSnapshotSerializer(many=True)
    values = serializers.SerializerMethodField()

    catalog = serializers.CharField(source='catalog.uri', default=None, read_only=True)

    class Meta:
        model = Project
        fields = (
            'title',
            'description',
            'catalog',
            'snapshots',
            'values',
            'created',
            'updated',
        )

    def get_values(self, obj):
        values = Value.objects.filter(project=obj, snapshot=None).select_related('attribute', 'option')
        serializer = ValueSerializer(instance=values, many=True)
        return serializer.data
