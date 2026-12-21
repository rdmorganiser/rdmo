from django.contrib.auth.models import User
from django.contrib.sites.models import Site

from rdmo.core.tests.utils import compute_checksum

from ..imports.copy import copy_project
from ..models import Project

project_id = 1
site_id = 2
user_id = 1
progress = (84, 136)


def test_copy_project(db, files):
    project = Project.objects.get(id=project_id)
    site = Site.objects.get(id=site_id)
    user = User.objects.get(id=user_id)
    project_copy = copy_project(project, site, [user])

    # re fetch the original project
    project = Project.objects.get(id=project_id)

    # check that site and owners are correct
    assert project_copy.site == site
    assert list(project_copy.owners) == [user]
    assert list(project_copy.user.values('id')) == [{'id': user.id}]

    # check that the progress was computed
    assert (project_copy.progress_count, project_copy.progress_total) == progress

    # check that no ids are the same
    assert project_copy.id != project.id
    assert not set(project_copy.snapshots.values_list('id')).intersection(set(project.snapshots.values_list('id')))
    assert not set(project_copy.values.values_list('id')).intersection(set(project.values.values_list('id')))

    # check the snapshots
    snapshot_fields = (
        'title',
        'description',
    )
    for snapshot_copy, snapshot in zip(
        project_copy.snapshots.values(*snapshot_fields),
        project.snapshots.values(*snapshot_fields),
        strict=True,
    ):
        assert snapshot_copy == snapshot

    # check the values
    value_fields = (
        'attribute',
        'set_prefix',
        'set_collection',
        'set_index',
        'collection_index',
        'text',
        'option',
        'value_type',
        'unit',
        'external_id',
    )
    ordering = (
        'attribute',
        'set_prefix',
        'set_index',
        'collection_index',
    )
    for value_copy, value in zip(
        project_copy.values.filter(snapshot=None).order_by(*ordering),
        project.values.filter(snapshot=None).order_by(*ordering),
        strict=True,
    ):
        for field in value_fields:
            assert getattr(value_copy, field) == getattr(value, field), field

        if value_copy.file:
            assert value_copy.file.path != value.file.path
            assert value_copy.file.path == value_copy.file.path.replace(
                f'/projects/{project.id}/values/{value.id}/',
                f'/projects/{project_copy.id}/values/{value_copy.id}/',
            )
            assert value_copy.file.size == value.file.size
            assert compute_checksum(value_copy.file.open('rb').read()) == compute_checksum(value.file.open('rb').read())
        else:
            assert not value.file

    for snapshot_copy, snapshot in zip(project_copy.snapshots.all(), project.snapshots.all(), strict=True):
        for value_copy, value in zip(
            project_copy.values.filter(snapshot=snapshot_copy).order_by(*ordering),
            project.values.filter(snapshot=snapshot).order_by(*ordering),
            strict=True,
        ):
            for field in value_fields:
                assert getattr(value_copy, field) == getattr(value, field)

            if value_copy.file:
                assert value_copy.file.path != value.file.path
                assert value_copy.file.path == value_copy.file.path.replace(
                    f'/projects/{project.id}/snapshot/{snapshot.id}/values/{value.id}/',
                    f'/projects/{project_copy.id}/snapshot/{snapshot.id}/values/{value_copy.id}/',
                )
                assert value_copy.file.size == value.file.size
                assert compute_checksum(value_copy.file.open('rb').read()) == compute_checksum(
                    value.file.open('rb').read()
                )
            else:
                assert not value.file


def test_copy_project_without_catalog(db, files):
    project = Project.objects.get(id=project_id)
    project.catalog = None
    project.save()

    site = Site.objects.get(id=site_id)
    user = User.objects.get(id=user_id)
    project_copy = copy_project(project, site, [user])

    # the project is copied, but there is no progress without a catalog
    assert project_copy.catalog is None
    assert (project_copy.progress_count, project_copy.progress_total) == (None, None)

    # the values and snapshots are still copied
    assert (
        project_copy.values.filter(snapshot=None).count()
        == project.values.filter(snapshot=None).exclude(attribute=None).count()
    )
    assert project_copy.snapshots.count() == project.snapshots.count()
