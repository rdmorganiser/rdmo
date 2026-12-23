import logging

from rdmo.core.import_helpers import ElementImportHelper, ExtraFieldHelper

from .models import Attribute
from .validators import AttributeLockedValidator, AttributeParentValidator, AttributeUniqueURIValidator

logger = logging.getLogger(__name__)


def build_attribute_path(instance: Attribute | None = None):
    # without a key, no path can be built, the missing key is reported by AttributeUniqueURIValidator
    if instance is not None and instance.key:
        return instance.build_path(instance.key, instance.parent)


def build_attribute_uri(instance: Attribute | None = None):
    if instance is not None and instance.path:
        return instance.build_uri(instance.uri_prefix, instance.path)


import_helper_attribute = ElementImportHelper(
    model=Attribute,
    common_fields=('uri_prefix', 'key', 'comment'),
    validators=(AttributeLockedValidator, AttributeParentValidator, AttributeUniqueURIValidator),
    foreign_fields=('parent',),
    extra_fields=(
        ExtraFieldHelper(field_name='path', callback=build_attribute_path, overwrite_in_element=True),
        ExtraFieldHelper(field_name='uri', callback=build_attribute_uri, overwrite_in_element=True),
    ),
)
