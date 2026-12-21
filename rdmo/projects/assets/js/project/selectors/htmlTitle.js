import { createSelector } from '@reduxjs/toolkit'
import { isNil } from 'lodash'

import { stripTags } from 'rdmo/core/assets/js/utils/html'

import { areaLabels } from '../constants/areas'

import { selectTransferLabel } from './transfer'

export const selectHtmlTitleParts = createSelector(
  [
    (state) => state.location,
    (state) => state.project.project?.title,
    (state) => state.document.views,
    (state) => state.snapshot.snapshots,
    (state) => state.export.exportList,
    (state) => state.import.importList,
    selectTransferLabel
  ],
  (location, projectTitle, views, snapshots, exportList, importList, transferLabel) => {
    const { area, detail, viewId, snapshotId, exportKey, importKey } = location
    if (!area || !projectTitle) return []

    const areaLabel = areaLabels[area]

    if (area === 'transfer') {
      const key = exportKey ?? importKey
      const list = isNil(exportKey) ? importList : exportList
      const label = isNil(key) ? undefined : list?.[key]?.label
      return [label ?? transferLabel, projectTitle]
    }

    if (area === 'documents' || area === 'snapshots') {
      const snapshotTitle = snapshots?.find((snapshot) => snapshot.id == snapshotId)?.title

      if (!isNil(viewId)) {
        const view = views?.find((view) => view.id == viewId)
        const viewTitle = view?.title ? stripTags(view.title) : undefined
        return [viewTitle || areaLabel, snapshotTitle, projectTitle]
      }

      const detailLabels = {
        questions: gettext('Questions'),
        answers: gettext('Answers')
      }
      const detailLabel = detailLabels[detail]
      if (!isNil(detailLabel)) {
        return [detailLabel, snapshotTitle, projectTitle]
      }

      return [isNil(snapshotId) ? areaLabel : areaLabels.documents, snapshotTitle, projectTitle]
    }

    return [areaLabel, projectTitle]
  }
)
