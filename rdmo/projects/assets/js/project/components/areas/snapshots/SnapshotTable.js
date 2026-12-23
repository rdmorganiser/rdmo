import React, { useState } from 'react'
import PropTypes from 'prop-types'
import { useDispatch, useSelector } from 'react-redux'

import { Link } from 'rdmo/core/assets/js/components'
import { useModal } from 'rdmo/core/assets/js/hooks'
import { formatDateTime } from 'rdmo/core/assets/js/utils/date'
import { selectPermissions } from 'rdmo/projects/assets/js/common/selectors/permissions'

import { navigateDashboard } from '../../../actions/navigationActions'
import { buildPath } from '../../../utils/location'
import { ExportDropdown } from '../../helper'

import EmptyTableRow from '../../../../common/components/EmptyTableRow'

import SnapshotDeleteModal from './SnapshotDeleteModal'
import SnapshotModal from './SnapshotModal'
import SnapshotRollbackModal from './SnapshotRollbackModal'

const SnapshotTable = ({ snapshots, onCreate}) => {
  const dispatch = useDispatch()
  const perms = useSelector(selectPermissions)

  const updateModal = useModal()
  const rollbackModal = useModal()
  const deleteModal = useModal()
  const [selectedSnapshot, setSelectedSnapshot] = useState(null)

  const openRollbackModal = (snapshot) => {
    setSelectedSnapshot(snapshot)
    rollbackModal.open()
  }

  const openUpdateModal = (snapshot) => {
    setSelectedSnapshot(snapshot)
    updateModal.open()
  }

  const openDeleteModal = (snapshot) => {
    setSelectedSnapshot(snapshot)
    deleteModal.open()
  }

  return (
    <div>
      <table className="table">
        <thead>
          <tr>
            <th style={{ width: '35%' }}>{gettext('Snapshot')}</th>
            <th style={{ width: '40%' }}>{gettext('Description')}</th>
            <th style={{ width: '15%' }}>{gettext('Created')}</th>
            <th style={{ width: '10%' }}></th>
          </tr>
        </thead>
        <tbody>
          {
            snapshots?.length ? (
              snapshots?.map((snapshot) => {
                const documentsLocation = { area: 'snapshots', snapshotId: snapshot.id }
                return (
                  <tr key={snapshot.id}>
                    <td>
                      <strong>{snapshot.title}</strong>
                    </td>
                    <td>
                      {snapshot.description}
                    </td>
                    <td>
                      {formatDateTime(snapshot.created, 'long')}
                    </td>
                    <td>
                      <div className="d-flex justify-content-end align-items-center gap-1">
                        {
                          perms.can_view_snapshot && (
                            <Link
                              title={gettext('View documents')}
                              href={buildPath(documentsLocation)}
                              onClick={() => dispatch(navigateDashboard(documentsLocation))}
                            >
                              <i className={'bi bi-file-text'} aria-hidden="true" />
                            </Link>
                          )
                        }
                        {
                          perms.can_change_snapshot && (
                            <button
                              type="button"
                              className="link"
                              aria-label={gettext('Update snapshot')}
                              title={gettext('Update snapshot')}
                              onClick={() => openUpdateModal(snapshot)}
                            >
                              <i className={'bi bi-pencil'} aria-hidden="true" />
                            </button>
                          )
                        }
                        {
                          perms.can_rollback_snapshot && (
                            <button
                              type="button"
                              className="link"
                              aria-label={gettext('Roll back to snapshot')}
                              title={gettext('Roll back to snapshot')}
                              onClick={() => openRollbackModal(snapshot)}
                            >
                              <i className={'bi bi-reply-fill'} aria-hidden="true" />
                            </button>
                          )
                        }
                        <ExportDropdown snapshotId={snapshot.id} iconOnly />
                        {
                          perms.can_delete_snapshot && (
                            <button
                              type="button"
                              className="link"
                              aria-label={gettext('Delete snapshot')}
                              title={gettext('Delete snapshot')}
                              onClick={() => openDeleteModal(snapshot)}
                            >
                              <i className={'bi bi-trash'} aria-hidden="true" />
                            </button>
                          )
                        }
                      </div>
                    </td>
                  </tr>
                )
              })
            ) : (
              <EmptyTableRow
                label={perms.can_add_snapshot ? gettext('Create new snapshot') : undefined}
                colSpan={4}
                message={gettext('There are currently no snapshots.')}
                onClick={perms.can_add_snapshot ? onCreate : undefined}
              />
            )
          }
        </tbody>
      </table>
      {
        selectedSnapshot && (
          <>
            <SnapshotModal
              show={updateModal.show}
              onClose={updateModal.close}
              snapshot={selectedSnapshot} />
            <SnapshotRollbackModal
              show={rollbackModal.show}
              onClose={rollbackModal.close}
              snapshot={selectedSnapshot} />
            <SnapshotDeleteModal
              show={deleteModal.show}
              onClose={deleteModal.close}
              snapshot={selectedSnapshot} />
          </>
        )
      }
    </div>
  )
}

SnapshotTable.propTypes = {
  snapshots: PropTypes.array,
  onCreate: PropTypes.func
}

export default SnapshotTable
