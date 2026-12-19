from rest_framework import serializers

from rdmo.core.serializers import (
    ElementModelSerializerMixin,
    ElementWarningSerializerMixin,
    MarkdownSerializerMixin,
    ReadOnlyObjectPermissionSerializerMixin,
    ThroughModelSerializerMixin,
    TranslationSerializerMixin,
)

from ...models import Page, QuestionSet, QuestionSetQuestion, QuestionSetQuestionSet
from ...validators import QuestionSetLockedValidator, QuestionSetQuestionSetValidator, QuestionSetUniqueURIValidator
from .question import QuestionNestedSerializer


class QuestionSetQuestionSetSerializer(serializers.ModelSerializer):

    class Meta:
        model = QuestionSetQuestionSet
        fields = (
            'questionset',
            'order',
        )


class QuestionSetQuestionSerializer(serializers.ModelSerializer):

    class Meta:
        model = QuestionSetQuestion
        fields = (
            'question',
            'order',
        )


class QuestionSetSerializer(ThroughModelSerializerMixin, TranslationSerializerMixin,
                            ElementModelSerializerMixin, ElementWarningSerializerMixin,
                            ReadOnlyObjectPermissionSerializerMixin, MarkdownSerializerMixin,
                            serializers.ModelSerializer):

    markdown_fields = ('title', 'help')

    model = serializers.SerializerMethodField()

    pages = serializers.PrimaryKeyRelatedField(queryset=Page.objects.all(), required=False, many=True)
    parents = serializers.PrimaryKeyRelatedField(queryset=QuestionSet.objects.all(), required=False, many=True)
    questionsets = QuestionSetQuestionSetSerializer(source='questionset_questionsets',
                                                    read_only=False, required=False, many=True)
    questions = QuestionSetQuestionSerializer(source='questionset_questions',
                                              read_only=False, required=False, many=True)

    warning = serializers.SerializerMethodField()
    read_only = serializers.SerializerMethodField()

    class Meta:
        model = QuestionSet
        fields = (
            'id',
            'model',
            'uri',
            'uri_prefix',
            'uri_path',
            'comment',
            'locked',
            'attribute',
            'is_collection',
            'title',
            'help',
            'verbose_name',
            'pages',
            'parents',
            'questionsets',
            'questions',
            'conditions',
            'editors',
            'warning',
            'read_only',
            'attribute_uri',
            'condition_uris',
        )
        trans_fields = (
            'title',
            'help',
            'verbose_name',
        )
        parent_fields = (
            ('pages', 'page', 'questionset', 'page_questionsets'),
            ('parents', 'parent', 'questionset', 'questionset_questionsets'),
        )
        through_fields = (
            ('questionsets', 'parent', 'questionset', 'questionset_questionsets'),
            ('questions', 'questionset', 'question', 'questionset_questions'),
        )
        extra_kwargs = {
            'uri_path': {'required': True},
        }
        validators = (
            QuestionSetUniqueURIValidator(),
            QuestionSetQuestionSetValidator(),
            QuestionSetLockedValidator(),
        )
        warning_fields = (
            'title',
        )


class QuestionSetNestedSerializer(
    ElementModelSerializerMixin,
    ElementWarningSerializerMixin,
    ReadOnlyObjectPermissionSerializerMixin,
    MarkdownSerializerMixin,
    serializers.ModelSerializer,
):
    markdown_fields = ('title',)

    model = serializers.SerializerMethodField()

    questionsets = QuestionSetQuestionSetSerializer(
        source="questionset_questionsets",
        read_only=False,
        required=False,
        many=True,
    )
    questions = QuestionSetQuestionSerializer(
        source="questionset_questions",
        read_only=False,
        required=False,
        many=True,
    )

    warning = serializers.SerializerMethodField()
    read_only = serializers.SerializerMethodField()

    elements = serializers.SerializerMethodField()

    class Meta:
        model = QuestionSet
        fields = (
            'id',
            'model',
            'uri',
            'locked',
            'attribute',
            'is_collection',
            'title',
            'questionsets',
            'questions',
            'conditions',
            'warning',
            'read_only',
            'attribute_uri',
            'condition_uris',
            'elements',
        )
        warning_fields = (
            'title',
        )

    def get_elements(self, obj):
        for element in obj.elements:
            if isinstance(element, QuestionSet):
                yield QuestionSetNestedSerializer(element, context=self.context).data
            else:
                yield QuestionNestedSerializer(element, context=self.context).data


class QuestionSetIndexSerializer(ElementModelSerializerMixin, serializers.ModelSerializer):

    model = serializers.SerializerMethodField()

    class Meta:
        model = QuestionSet
        fields = (
            'id',
            'model',
            'uri',
        )
