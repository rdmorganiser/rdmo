import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { isNil } from 'lodash'

import { useConfig } from 'rdmo/core/assets/js/hooks'

import Html from 'rdmo/core/assets/js/components/Html'

import { downloadAnswers, downloadQuestions, downloadView } from '../../../actions/documentActions'
import { navigateDashboard } from '../../../actions/navigationActions'
import { documentLabels } from '../../../constants/documents'

import DownloadDropdown from './DownloadDropdown'
import HelpTextToggle from './HelpTextToggle'
import SnapshotsDropdown from './SnapshotsDropdown'

const Document = () => {
  const dispatch = useDispatch()

  const { snapshotId, viewId, detail } = useSelector((state) => state.location)
  const [includeHelp] = useConfig('document.includeHelp', false)
  const { current } = useSelector((state) => state.document)

  const reloadView = () => {
    const area = snapshotId == null ? 'documents' : 'snapshots'
    dispatch(navigateDashboard({area, snapshotId, viewId, detail}))
  }

  const handleSnapshotChange = (snapshot) => {
    if (isNil(snapshot)) {
      dispatch(navigateDashboard({ area: 'documents', snapshotId: null, viewId, detail }))
    } else {
      dispatch(navigateDashboard({ area: 'snapshots', snapshotId: snapshot.id, viewId, detail }))
    }
  }

  const handleExport = (format) => {
    if ('questions' == detail) {
      dispatch(downloadQuestions(format, {
        include_help: includeHelp
      }))
    } else if ('answers' == detail) {
      dispatch(downloadAnswers(snapshotId, format, {
        include_help: includeHelp
      }))
    } else if (!isNil(viewId)) {
      dispatch(downloadView(snapshotId, viewId, format))
    }
  }

  // the title and help for questions and answers are set here, for views they come from the api
  const { title, help } = documentLabels[detail] ?? current ?? {}

  const handleBack = () => {
    if (isNil(snapshotId)) {
      dispatch(navigateDashboard({ area: 'documents' }))
    } else {
      dispatch(navigateDashboard({ area: 'snapshots', snapshotId }))
    }
  }

  return current && (
    <div className="project-document">
      <div className="d-lg-flex justify-content-between align-items-center gap-3 mb-5">
        <h1 className="flex-grow-1 mb-lg-0">
          <Html html={title} />
        </h1>
        <button className="link" onClick={handleBack}>
          <i className="bi bi-arrow-left"></i> {gettext('Back')}
        </button>
        {
          ['answers', 'questions'].includes(detail) && (
            <HelpTextToggle onChanged={reloadView}/>
          )
        }
        <SnapshotsDropdown onChange={handleSnapshotChange}/>
        <DownloadDropdown onExport={handleExport} />
      </div>
      {
        help && (
          <div className="help-text mb-3">
            <Html html={help} />
          </div>
        )
      }
      <div className="card card-tile">
        <div className="card-body">
          <Html html={current.html} />
        </div>
      </div>
    </div>
  )
}

export default Document
