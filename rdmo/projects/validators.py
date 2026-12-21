from datetime import datetime, timedelta
from math import isfinite

from django.conf import settings
from django.core.exceptions import MultipleObjectsReturned, ObjectDoesNotExist, ValidationError
from django.core.validators import EmailValidator, MaxValueValidator, MinValueValidator, RegexValidator, URLValidator
from django.db.models import Q
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext_lazy as _

from rest_framework import serializers

from rdmo.core.constants import (
    VALUE_TYPE_BOOLEAN,
    VALUE_TYPE_DATE,
    VALUE_TYPE_DATETIME,
    VALUE_TYPE_EMAIL,
    VALUE_TYPE_FILE,
    VALUE_TYPE_FLOAT,
    VALUE_TYPE_INTEGER,
    VALUE_TYPE_PHONE,
    VALUE_TYPE_URL,
)
from rdmo.core.utils import human2bytes
from rdmo.core.validators import InstanceValidator
from rdmo.questions.constants import WIDGET_TYPE_RANGE
from rdmo.questions.models import Question

from .models import Value


class ProjectParentValidator(InstanceValidator):
    def __call__(self, data, serializer=None):
        instance = self.get_instance(serializer)

        parent = data.get('parent')
        if instance and instance.id and parent in instance.get_descendants(include_self=True):
            self.raise_validation_error(
                {
                    'parent': [_('A project may not be moved to be a child of itself or one of its descendants.')],
                },
                serializer,
            )


class ValueConflictValidator:
    requires_context = True

    existing_message = _('An existing value for this attribute/set_prefix/set_index/collection_index was found.')

    def __call__(self, data, serializer):
        if serializer.instance:
            # for an update, check if the value was updated in the meantime
            updated = serializer.context['view'].request.data.get('updated')

            if updated is not None:
                try:
                    self.validate(serializer.instance, parse_datetime(updated))
                except ValidationError as e:
                    raise serializers.ValidationError({'conflict': e.messages}) from e
        else:
            # for a new value, check if there is already a value with the same attribute and indexes
            get_kwargs = {
                'attribute': data.get('attribute'),
                'set_prefix': data.get('set_prefix'),
                'set_index': data.get('set_index'),
            }

            # check the widget type, which is provided with the post request
            widget_type = serializer.context['view'].request.data.get('widget_type')
            if widget_type == 'checkbox':
                # for checkboxes, fail if a value with the same option exists. Dynamic optionset provider
                # values do not have an option FK, so use their external_id instead.
                if data.get('option') is None and data.get('external_id'):
                    get_kwargs['external_id'] = data.get('external_id')
                else:
                    get_kwargs['option'] = data.get('option')
            else:
                # for all other widget_types, fail if a value with the same collection_index exist
                get_kwargs['collection_index'] = data.get('collection_index')

            try:
                serializer.context['view'].project.values.filter(snapshot=None).get(**get_kwargs)
            except ObjectDoesNotExist:
                return
            except MultipleObjectsReturned:
                pass

            raise serializers.ValidationError({'conflict': [self.existing_message]})

    def validate(self, value, updated):
        # the value was removed or updated (beyond the threshold) since the given updated timestamp
        if value is None or (
            abs(updated - value.updated) > timedelta(seconds=settings.PROJECT_VALUES_CONFLICT_THRESHOLD)
        ):
            raise ValidationError(_('A newer version of this value was found.'))


class ValueQuotaValidator:
    requires_context = True

    def __call__(self, data, serializer):
        if serializer.context['view'].action == 'create' and data.get('value_type') == VALUE_TYPE_FILE:
            project = serializer.context['view'].project
            if project.file_size > human2bytes(settings.PROJECT_FILE_QUOTA):
                raise serializers.ValidationError({'quota': [_('You have reached the file quota for this project.')]})


class ValueRangeValidator:
    requires_context = True

    def __call__(self, data, serializer):
        number = self.get_number(data.get('text'))
        if number is None:
            return

        attribute = data.get('attribute') or getattr(serializer.instance, 'attribute', None)
        try:
            self.validate(number, attribute, serializer.context['view'].project)
        except ValidationError as e:
            raise serializers.ValidationError({'text': e.messages}) from e

    def validate(self, number, attribute, project):
        if attribute is None or not project.catalog_id:
            return
        if not attribute.questions.filter(
            Q(widget_type=WIDGET_TYPE_RANGE) | Q(minimum__isnull=False) | Q(maximum__isnull=False),
        ).exists():
            return

        project.prefetch_catalog()
        questions = Question.objects.filter_by_catalog(project.catalog).filter(attribute=attribute)
        bounds = {self.get_bounds(question) for question in questions}

        # A value identifies its attribute, which may be shared by questions with different settings.
        if len(bounds) != 1:
            return

        self.validate_bounds(number, *bounds.pop())

    @staticmethod
    def get_number(text):
        # return the text as a finite number, or None if the text is not a number
        if not text:
            return None

        try:
            number = float(text)
        except ValueError:
            return None

        return number if isfinite(number) else None

    @staticmethod
    def get_bounds(question):
        # return the minimum and maximum of a question, the range widget has a default range of 0 to 100
        minimum, maximum = question.minimum, question.maximum
        if question.widget_type == WIDGET_TYPE_RANGE:
            minimum = 0 if minimum is None else minimum
            maximum = 100 if maximum is None else maximum
        return minimum, maximum

    @staticmethod
    def validate_bounds(number, minimum, maximum):
        if minimum is not None:
            MinValueValidator(minimum)(number)
        if maximum is not None:
            MaxValueValidator(maximum)(number)


class ValueTypeValidator:
    def __call__(self, data):
        text = data.get('text')
        value_type = data.get('value_type')

        try:
            self.validate(text, value_type)
        except ValidationError as e:
            raise serializers.ValidationError({'text': e.messages}) from e

    def validate(self, text, value_type):
        if text and settings.PROJECT_VALUES_VALIDATION:
            if value_type == VALUE_TYPE_URL and settings.PROJECT_VALUES_VALIDATION_URL:
                URLValidator()(text)

            elif value_type == VALUE_TYPE_INTEGER and settings.PROJECT_VALUES_VALIDATION_INTEGER:
                RegexValidator(
                    settings.PROJECT_VALUES_VALIDATION_INTEGER_REGEX,
                    settings.PROJECT_VALUES_VALIDATION_INTEGER_MESSAGE,
                )(text)

            elif value_type == VALUE_TYPE_FLOAT and settings.PROJECT_VALUES_VALIDATION_FLOAT:
                RegexValidator(
                    settings.PROJECT_VALUES_VALIDATION_FLOAT_REGEX,
                    settings.PROJECT_VALUES_VALIDATION_FLOAT_MESSAGE,
                )(text)

            elif value_type == VALUE_TYPE_BOOLEAN and settings.PROJECT_VALUES_VALIDATION_BOOLEAN:
                RegexValidator(
                    settings.PROJECT_VALUES_VALIDATION_BOOLEAN_REGEX,
                    settings.PROJECT_VALUES_VALIDATION_BOOLEAN_MESSAGE,
                )(text)

            elif value_type == VALUE_TYPE_DATE and settings.PROJECT_VALUES_VALIDATION_DATE:
                RegexValidator(
                    settings.PROJECT_VALUES_VALIDATION_DATE_REGEX,
                    settings.PROJECT_VALUES_VALIDATION_DATE_MESSAGE,
                )(text)

            elif value_type == VALUE_TYPE_DATETIME and settings.PROJECT_VALUES_VALIDATION_DATETIME:
                try:
                    datetime.fromisoformat(text)
                except ValueError as e:
                    raise ValidationError(_('Enter a valid date and time.')) from e

            elif value_type == VALUE_TYPE_EMAIL and settings.PROJECT_VALUES_VALIDATION_EMAIL:
                EmailValidator()(text)

            elif value_type == VALUE_TYPE_PHONE and settings.PROJECT_VALUES_VALIDATION_PHONE:
                RegexValidator(
                    settings.PROJECT_VALUES_VALIDATION_PHONE_REGEX,
                    settings.PROJECT_VALUES_VALIDATION_PHONE_MESSAGE,
                )(text)


class ProjectFieldsValidator:
    requires_context = True

    def __call__(self, data, serializer):
        errors = {}
        for field, question in serializer.context['project_fields'].items():
            field_data = data.get(field)
            if field_data is None:
                continue

            # the option needs to belong to an optionset of the question
            option = field_data.get('option')
            if option is not None and not any(
                option == optionset_option.option_id
                for optionset in question.optionsets.all()
                for optionset_option in optionset.optionset_options.all()
            ):
                errors[field] = {'option': [_('This option is not available for this question.')]}
                continue

            # the text needs to match the value_type of the question
            text = field_data.get('text')
            try:
                ValueTypeValidator().validate(text, question.value_type)
            except ValidationError as e:
                errors[field] = {'text': e.messages}
                continue

            # a number needs to be within the minimum and maximum of the question
            number = ValueRangeValidator.get_number(text)
            if number is not None:
                try:
                    ValueRangeValidator.validate_bounds(number, *ValueRangeValidator.get_bounds(question))
                except ValidationError as e:
                    errors[field] = {'text': e.messages}

        if errors:
            raise serializers.ValidationError(errors)


class ProjectFieldsConflictValidator:
    requires_context = True

    def __call__(self, data, serializer):
        # the validator is used for the nested fields of the project, so the project is the instance of the parent
        project = serializer.parent.instance if serializer.parent else None
        if project is None:
            # a new project has no values, which could be outdated
            return

        errors = {}
        for field, question in serializer.context['project_fields'].items():
            # without updated, the client expects that no value exists yet,
            # otherwise the timestamp is checked against the existing value
            field_data = data.get(field)
            if field_data is None:
                continue

            value = Value.objects.filter(
                project=project,
                snapshot=None,
                attribute=question.attribute,
                set_prefix='',
                set_index=0,
                collection_index=0,
            ).first()

            if field_data.get('updated') is None:
                if value is not None:
                    errors[field] = {'conflict': [ValueConflictValidator.existing_message]}
                continue

            try:
                ValueConflictValidator().validate(value, field_data['updated'])
            except ValidationError as e:
                errors[field] = {'conflict': e.messages}

        if errors:
            raise serializers.ValidationError(errors)
