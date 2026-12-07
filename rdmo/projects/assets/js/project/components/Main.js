import React, { useEffect } from 'react'
import { useSelector } from 'react-redux'
import { isNil } from 'lodash'

import Errors from 'rdmo/core/assets/js/components/Errors'

import { areaLabels } from '../utils/translations'

import Dashboard from './areas/Dashboard'
import Documents from './areas/Documents'
import Document from './areas/documents/Document'
import Information from './areas/Information'
import Integrations from './areas/Integrations'
import Interview from './areas/Interview'
import Memberships from './areas/Memberships'
import Snapshots from './areas/Snapshots'
import Transfer from './areas/Transfer'
import Export from './areas/transfer/Export'
import Import from './areas/transfer/Import'

const Main = () => {
  const { area, snapshotId, viewId, detail, exportKey, importKey } = useSelector((state) => state.location)
  const { project } = useSelector((state) => state.project)
  const showDocument = !isNil(viewId) || ['questions', 'answers'].includes(detail)
  const projectTitle = project?.title
  const areaLabel = areaLabels[area]

  useEffect(() => {
    if (projectTitle) {
      document.title = typeof areaLabel === 'string' ? `${areaLabel} · ${projectTitle}` : projectTitle
    }
  }, [areaLabel, projectTitle])

  const renderArea = () => {
    switch (area) {
      case 'dashboard':
        return <Dashboard />
      case 'interview':
        return <Interview />
      case 'documents':
        return showDocument ? <Document /> : <Documents />
      case 'snapshots':
        if (isNil(snapshotId)) {
          return <Snapshots />
        } else if (!isNil(exportKey)) {
          return <Export />
        } else {
          return showDocument ? <Document /> : <Documents />
        }
      case 'information':
        return <Information />
      case 'memberships':
        return <Memberships />
      case 'transfer':
        return !isNil(exportKey) ? <Export /> : (!isNil(importKey) ? <Import /> : <Transfer />)
      case 'integrations':
        return <Integrations />
      default:
        return <h2>Page Not Found</h2>
    }
  }

  return area && project && (
    <div className="container-lg gx-0">
      <Errors />
      {renderArea()}
    </div>
  )
}

export default Main
