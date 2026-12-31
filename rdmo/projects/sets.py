from collections import defaultdict
from dataclasses import dataclass, replace

from django.core.exceptions import ValidationError
from django.db.models import Max, Min, Q, prefetch_related_objects
from django.utils.translation import gettext_lazy as _

from rdmo.questions.constants import WIDGET_TYPE_SELECT_CREATABLE
from rdmo.questions.models import Page, QuestionSet
from rdmo.questions.prefetch import get_catalog_prefetch_lookups

from .exceptions import SetConflict
from .models import Project, Snapshot, Value
from .utils import compute_child_set_prefix, compute_set_indices, match_set_indices


@dataclass(frozen=True)
class ValueSet:
    """Coordinates and catalogue scope of one operation, independent of stored answers."""

    project: Project
    snapshot: Snapshot | None
    element: Page | QuestionSet
    set_prefix: str
    set_index: int
    paths: frozenset

    @property
    def is_block(self):
        return isinstance(self.element, QuestionSet)

    @property
    def child_prefix(self):
        return compute_child_set_prefix((self.set_prefix, self.set_index))

    def includes(self, owners):
        if self.paths.isdisjoint(owners):
            return False
        if not self.paths.issuperset(owners):
            raise SetConflict(_('An answer also belongs to another collection.'))
        return True

    def new_marker(self, title):
        if self.is_block or not self.element.attribute_id:
            raise ValidationError(_('Only a tab with an attribute can be named.'))
        return Value(
            project=self.project,
            attribute_id=self.element.attribute_id,
            set_prefix=self.set_prefix,
            set_index=self.set_index,
            set_collection=True,
            text=title,
        )

    def marker(self, values):
        if not self.element.attribute_id:
            return None
        key = self.element.attribute_id, self.set_prefix, self.set_index
        markers = [v for v in values if (v.attribute_id, v.set_prefix, v.set_index) == key]
        if len(markers) > 1:
            raise SetConflict(_('Multiple values identify the same collection.'))
        return markers[0] if markers else None


class ValueSets:
    """Resolve collection membership against every path in the current catalogue."""

    def __init__(self, project, snapshot=None, *, check_options=False):
        if project.catalog is None:
            raise SetConflict(_('This project has no catalogue.'))
        if snapshot and snapshot.project_id != project.pk:
            raise ValidationError(_('Invalid source snapshot.'))
        self.project = project
        self.snapshot = snapshot
        self.check_options = check_options
        self.elements = {}
        self.locations = defaultdict(dict)
        lookups = get_catalog_prefetch_lookups(optionsets=check_options, options=check_options)
        prefetch_related_objects([project.catalog], *lookups)
        for section in project.catalog.catalog_sections.all():
            for page in section.section.section_pages.all():
                self.collect_element((section, page), (page.page,))

    def collect_element(self, path, elements):
        # Through instances distinguish repeated attachments of the same element.
        element = elements[-1]
        if element in elements[:-1]:
            raise SetConflict(_('The catalogue contains a circular reference.'))
        self.elements[path] = elements
        if isinstance(element, Page):
            questions, children = element.page_questions.all(), element.page_questionsets.all()
        else:
            questions, children = element.questionset_questions.all(), element.questionset_questionsets.all()
        if element.attribute_id:
            self.locations[element.attribute_id][path] = []
        for link in questions:
            if link.question.attribute_id:
                self.locations[link.question.attribute_id].setdefault(path, []).append(link.question)
        for link in children:
            self.collect_element((*path, link), (*elements, link.questionset))

    def resolve_owners(self, attribute_id, prefix, index):
        """Match both persisted and proposed answers, even without a set marker."""
        indices = compute_set_indices(prefix, index)
        return {
            path: questions
            for path, questions in self.locations.get(attribute_id, {}).items()
            if match_set_indices(self.elements[path], indices)
        }

    def get_value_set(self, path, prefix, index):
        element = self.elements[path][-1]
        # Only tabs intentionally span pages. Nested blocks stay on their own path.
        if isinstance(element, Page) and element.attribute_id:
            paths = frozenset(
                p
                for p, elements in self.elements.items()
                if elements[0].is_collection and elements[0].attribute_id == element.attribute_id
            )
        else:
            paths = frozenset(p for p in self.elements if p[: len(path)] == path)
        return ValueSet(self.project, self.snapshot, element, prefix, index, paths)

    def get_by_element(self, *, page_id, element_type, element_id, set_prefix, set_index, ancestor_ids=None):
        indices = compute_set_indices(set_prefix, set_index)
        paths = [
            path
            for path, elements in self.elements.items()
            if elements[0].pk == page_id
            and elements[-1].pk == element_id
            and elements[-1]._meta.model_name == element_type
            and (ancestor_ids is None or [e.pk for e in elements[1:-1]] == ancestor_ids)
            and match_set_indices(elements, indices)
        ]
        if not paths:
            raise ValidationError(_('Invalid catalogue element or set prefix.'))
        if len(paths) != 1:
            raise SetConflict(_('The catalogue element is ambiguous.'))
        if not self.elements[paths[0]][-1].is_collection:
            raise ValidationError(_('Invalid collection or set coordinates.'))
        return self.get_value_set(paths[0], set_prefix, set_index)

    def get_by_marker(self, marker):
        resolve = self.resolve_stored_owners if marker.pk else self.resolve_owners
        owners = resolve(marker.attribute_id, marker.set_prefix, marker.set_index)
        paths = [
            path
            for path in owners
            if self.elements[path][-1].attribute_id == marker.attribute_id and self.elements[path][-1].is_collection
        ]
        if not paths or (len(paths) > 1 and marker.set_prefix):
            raise SetConflict(_('The value does not identify a unique collection.'))
        # A shared tab value identifies the group. Use its first page for notifications.
        return self.get_value_set(paths[0], marker.set_prefix, marker.set_index)

    def get_candidate_values(self, selection):
        attributes = [attr for attr, paths in self.locations.items() if not selection.paths.isdisjoint(paths)]
        return self.project.values.filter(snapshot=self.snapshot, attribute_id__in=attributes)

    def resolve_stored_owners(self, attribute, prefix, index):
        try:
            return self.resolve_owners(attribute, prefix, index)
        except ValidationError as exc:
            raise SetConflict(_('Cannot safely interpret stored set coordinates.')) from exc

    def get_values(self, selection, expected_value_id=None):
        prefix = selection.child_prefix
        candidates = (
            self.get_candidate_values(selection)
            .filter(
                Q(set_prefix=selection.set_prefix, set_index=selection.set_index)
                | Q(set_prefix=prefix)
                | Q(set_prefix__startswith=f'{prefix}|')
            )
            .select_related('attribute', 'option')
            .order_by('attribute_id', 'set_prefix', 'set_index', 'collection_index', 'pk')
        )

        # A row may match several catalogue paths. Include it once only when all
        # of those paths belong to this operation. Preserve every checkbox row.
        values = [
            v
            for v in candidates
            if selection.includes(self.resolve_stored_owners(v.attribute_id, v.set_prefix, v.set_index))
        ]
        if expected_value_id is not None and not any(v.pk == expected_value_id for v in values):
            raise SetConflict(_('The set has changed. Reload the questionnaire and try again.'))
        return values

    def get_set_and_values(self, selector, expected_value_id=None):
        if not isinstance(selector, Value):
            selection = self.get_by_element(**selector)
            return selection, self.get_values(selection, expected_value_id)

        # A tab marker must still be the unique marker at the selected coordinates.
        if selector.project_id != self.project.pk or not selector.pk:
            raise ValidationError(_('Invalid set value.'))
        selection = self.get_by_marker(selector)
        values = self.get_values(selection)
        if selection.marker(values) != selector:
            raise SetConflict(_('The set value has changed.'))
        return selection, values

    def accepts_value(self, destination, value, prefix, index):
        owners = self.resolve_owners(value.attribute_id, prefix, index)
        if not destination.includes(owners):
            return False
        if self.check_options:
            # The destination questions may offer different options from the source.
            for question in (q for questions in owners.values() for q in questions):
                option_sets = list(question.optionsets.all())
                option_ids = {option.option_id for options in option_sets for option in options.optionset_options.all()}
                if value.option_id is not None:
                    if value.option_id not in option_ids:
                        return False
                elif option_ids and question.widget_type != WIDGET_TYPE_SELECT_CREATABLE:
                    if not (value.external_id and any(options.has_provider for options in option_sets)):
                        return False
        return True

    def get_next_set(self, source, minimum):
        prefix = source.set_prefix
        candidates = self.get_candidate_values(source).filter(set_index__gte=0)
        if prefix:
            candidates = candidates.filter(Q(set_prefix=prefix) | Q(set_prefix__startswith=f'{prefix}|'))
        depth = len(prefix.split('|')) if prefix else 0
        positions = candidates.order_by().values_list('attribute_id', 'set_prefix')
        index = minimum
        # A descendant may be the only evidence of a sibling. Use the lowest
        # index to find valid non-collections even alongside stray higher indices.
        for attr, stored, first, last in positions.annotate(Min('set_index'), Max('set_index')):
            if not source.paths.isdisjoint(self.resolve_stored_owners(attr, stored, first)):
                sibling = last if stored == prefix else int(stored.split('|')[depth])
                index = max(index, sibling + 1)
        return replace(source, snapshot=None, set_index=index)
