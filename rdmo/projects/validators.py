from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import MultipleObjectsReturned, ObjectDoesNotExist, ValidationError
from django.core.validators import EmailValidator, MaxValueValidator, MinValueValidator, RegexValidator, URLValidator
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


class ProjectParentValidator(InstanceValidator):

    def __call__(self, data, serializer=None):
        instance = self.get_instance(serializer)

        parent = data.get('parent')
        if instance and instance.id and parent in instance.get_descendants(include_self=True):
            self.raise_validation_error({
                'parent': [_('A project may not be moved to be a child of itself or one of its descendants.')]
            }, serializer)


class ValueConflictValidator:

    requires_context = True

    def __call__(self, data, serializer):
        if serializer.instance:
            # for an update, check if the value was updated in the meantime
            updated = serializer.context['view'].request.data.get('updated')

            if updated is not None:
                delta = abs(parse_datetime(updated) - serializer.instance.updated)
                if delta > timedelta(seconds=settings.PROJECT_VALUES_CONFLICT_THRESHOLD):
                    raise serializers.ValidationError({
                        'conflict': [_('A newer version of this value was found.')]
                    })
        else:
            # for a new value, check if there is already a value with the same attribute and indexes
            get_kwargs = {
                'attribute': data.get('attribute'),
                'set_prefix': data.get('set_prefix'),
                'set_index': data.get('set_index')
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

            raise serializers.ValidationError({
                'conflict': [_('An existing value for this attribute/set_prefix/set_index/collection_index'
                              ' was found.')]
            })


class ValueQuotaValidator:

    requires_context = True

    def __call__(self, data, serializer):
        if serializer.context['view'].action == 'create' and data.get('value_type') == VALUE_TYPE_FILE:
            project = serializer.context['view'].project
            if project.file_size > human2bytes(settings.PROJECT_FILE_QUOTA):
                raise serializers.ValidationError({
                    'quota': [_('The file quota for this project has been reached.')]
                })


class ValueTypeValidator:

    requires_context = True

    def __call__(self, data, serializer=None):
        text = data.get('text')
        value_type = data.get('value_type')

        try:
            self.validate(text, value_type)
            if text and serializer is not None:
                attribute = data.get('attribute') or getattr(serializer.instance, 'attribute', None)
                self.validate_range(text, attribute, serializer.context['view'].project)
        except ValidationError as e:
            raise serializers.ValidationError({
                'text': e.messages
            }) from e

    def validate_range(self, text, attribute, project):
        if attribute is None or not project.catalog_id:
            return
        if not attribute.questions.filter(widget_type=WIDGET_TYPE_RANGE).exists():
            return

        catalog = project.catalog
        catalog.prefetch_elements()
        bounds = {
            (question.widget_type,
             question.minimum if question.minimum is not None else 0,
             question.maximum if question.maximum is not None else 100)
            for question in catalog.questions if question.attribute_id == attribute.pk
        }
        # A value identifies its attribute, which may be shared by questions with different settings.
        if len(bounds) != 1:
            return

        widget_type, minimum, maximum = bounds.pop()
        if widget_type != WIDGET_TYPE_RANGE:
            return

        try:
            number = Decimal(text)
        except InvalidOperation as e:
            raise ValidationError(_('Enter a valid number.')) from e
        if not number.is_finite():
            raise ValidationError(_('Enter a valid number.'))

        MinValueValidator(Decimal(str(minimum)))(number)
        MaxValueValidator(Decimal(str(maximum)))(number)

    def validate(self, text, value_type):
        if text and settings.PROJECT_VALUES_VALIDATION:
            if value_type == VALUE_TYPE_URL and settings.PROJECT_VALUES_VALIDATION_URL:
                URLValidator()(text)

            elif value_type == VALUE_TYPE_INTEGER and settings.PROJECT_VALUES_VALIDATION_INTEGER:
                RegexValidator(
                    settings.PROJECT_VALUES_VALIDATION_INTEGER_REGEX,
                    settings.PROJECT_VALUES_VALIDATION_INTEGER_MESSAGE
                )(text)

            elif value_type == VALUE_TYPE_FLOAT and settings.PROJECT_VALUES_VALIDATION_FLOAT:
                RegexValidator(
                    settings.PROJECT_VALUES_VALIDATION_FLOAT_REGEX,
                    settings.PROJECT_VALUES_VALIDATION_FLOAT_MESSAGE
                )(text)

            elif value_type == VALUE_TYPE_BOOLEAN and settings.PROJECT_VALUES_VALIDATION_BOOLEAN:
                RegexValidator(
                    settings.PROJECT_VALUES_VALIDATION_BOOLEAN_REGEX,
                    settings.PROJECT_VALUES_VALIDATION_BOOLEAN_MESSAGE
                )(text)

            elif value_type == VALUE_TYPE_DATE and settings.PROJECT_VALUES_VALIDATION_DATE:
                RegexValidator(
                    settings.PROJECT_VALUES_VALIDATION_DATE_REGEX,
                    settings.PROJECT_VALUES_VALIDATION_DATE_MESSAGE
                )(text)

            elif value_type == VALUE_TYPE_DATETIME and settings.PROJECT_VALUES_VALIDATION_DATETIME:
                try:
                    datetime.fromisoformat(text)
                except ValueError as e:
                    raise ValidationError(_('Enter a valid datetime.')) from e

            elif value_type == VALUE_TYPE_EMAIL and settings.PROJECT_VALUES_VALIDATION_EMAIL:
                EmailValidator()(text)

            elif value_type == VALUE_TYPE_PHONE and settings.PROJECT_VALUES_VALIDATION_PHONE:
                RegexValidator(
                    settings.PROJECT_VALUES_VALIDATION_PHONE_REGEX,
                    settings.PROJECT_VALUES_VALIDATION_PHONE_MESSAGE
                )(text)
