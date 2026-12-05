import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { isEmpty, isNil } from 'lodash'

import { selectPermissions } from 'rdmo/projects/assets/js/common/selectors/permissions'

import { downloadAnswers, downloadView } from '../../actions/documentActions'
import { downloadExport } from '../../actions/exportActions'
import { navigateDashboard } from '../../actions/navigationActions'

import DocumentTile from './documents/DocumentTile'
import SnapshotsDropdown from './documents/SnapshotsDropdown'

const Documents = () => {
  const dispatch = useDispatch()

  const { snapshotId, viewId, detail } = useSelector((state) => state.location)
  const views = useSelector((state) => state.document.views) ?? []
  const exportList = useSelector((state) => state.export.exportList) ?? {}
  const perms = useSelector(selectPermissions)

  // exports which are downloaded directly, only for the current project (not for snapshots)
  const downloadExports = (perms.can_export_project && !snapshotId) ? (
    Object.entries(exportList).filter(([, { download }]) => download)
  ) : []
  const area = snapshotId ? 'snapshots' : 'documents'

  const handleSnapshotChange = (snapshot) => {
    if (isNil(snapshot)) {
      dispatch(navigateDashboard({ area: 'documents', viewId, detail }))
    } else {
      dispatch(navigateDashboard({ area: 'snapshots', snapshotId: snapshot.id, viewId, detail }))
    }
  }

  return (
    <div className="project-documents">
      <div className="d-lg-flex justify-content-between align-items-center mb-5">
        <h1 className="mb-lg-0">{gettext('Documents')}</h1>
        <SnapshotsDropdown onChange={handleSnapshotChange}/>
      </div>

      <h2>{gettext('Data management plans')}</h2>
      <div className="row mb-4">
        {
          views.map((view) => (
            <div key={view.id} className="col-lg-6">
              <DocumentTile
                title={view.title}
                help={view.help}
                onClick={() => dispatch(navigateDashboard({ area, snapshotId, viewId: view.id }))}
                onExport={(format) => dispatch(downloadView(snapshotId, view.id, format))}
              />
            </div>
          ))
        }
      </div>

      <h2>{gettext('Additional documents')}</h2>
      <div className="row mb-4">
        <div className="col-lg-6">
          <DocumentTile
            title={gettext('List all questions')}
            help={gettext('Overview of all questions. Optionally with help texts.')}
            onClick={() => dispatch(navigateDashboard({ area, snapshotId, detail: 'questions' }))}
            onExport={(format) => dispatch(downloadAnswers(snapshotId, format, {'hide_answers': 'true'}))}
          />
        </div>
        <div className="col-lg-6">
          <DocumentTile
            title={gettext('List all answers')}
            help={gettext('Overview of all questions and answers. Optionally with help texts.')}
            onClick={() => dispatch(navigateDashboard({ area, snapshotId, detail: 'answers' }))}
            onExport={(format) => dispatch(downloadAnswers(snapshotId, format, {'hide_answers': 'false'}))}
          />
        </div>
      </div>

      {
        !isEmpty(downloadExports) && (
          <>
            <h2>{gettext('Exports')}</h2>
            <div className="row mb-4">
              {
                downloadExports.map(([key, { label, description }]) => (
                  <div key={key} className="col-lg-6">
                    <DocumentTile
                      title={label}
                      help={description}
                      onDownload={() => dispatch(downloadExport(key))}
                    />
                  </div>
                ))
              }
            </div>
          </>
        )
      }
    </div>
  )
}

export default Documents
