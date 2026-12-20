import React from 'react'
import { useSelector } from 'react-redux'
import { isNil } from 'lodash'

import { useHtmlTitle } from 'rdmo/core/assets/js/hooks'

import Errors from 'rdmo/core/assets/js/components/Errors'

import { selectHtmlTitleParts } from '../selectors/htmlTitle'

import Dashboard from './areas/Dashboard'
import Documents from './areas/Documents'
import Document from './areas/documents/Document'
import Information from './areas/Information'
import Integrations from './areas/Integrations'
import Memberships from './areas/Memberships'
import Questionnaire from './areas/Questionnaire'
import Snapshots from './areas/Snapshots'
import Transfer from './areas/Transfer'
import Export from './areas/transfer/Export'
import Import from './areas/transfer/Import'

const Main = () => {
  const { area, snapshotId, viewId, detail, exportKey, importKey } = useSelector((state) => state.location)
  const { project } = useSelector((state) => state.project)
  const htmlTitleParts = useSelector(selectHtmlTitleParts)
  const showDocument = !isNil(viewId) || ['questions', 'answers'].includes(detail)

  useHtmlTitle(...htmlTitleParts)

  const renderArea = () => {
    switch (area) {
      case 'dashboard':
        return <Dashboard />
      case 'questionnaire':
        return <Questionnaire />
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
