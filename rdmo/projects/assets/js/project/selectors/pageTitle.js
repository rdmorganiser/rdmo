import { createSelector } from '@reduxjs/toolkit'
import { isNil } from 'lodash'

import { stripTags } from 'rdmo/core/assets/js/utils/html'

import { areaLabels } from '../utils/translations'

const detailLabels = { questions: gettext('Questions'), answers: gettext('Answers') }

export const selectPageTitle = createSelector(
  [
    (state) => state.location,
    (state) => state.project.project?.title,
    (state) => state.document.views,
    (state) => state.snapshot.snapshots
  ],
  ({ area, detail, viewId, snapshotId }, projectTitle, views, snapshots) => {
    if (!area || !projectTitle) return

    const isDocumentArea = area === 'documents' || area === 'snapshots'
    const view = isDocumentArea && views?.find(({ id }) => id == viewId)
    const snapshot = isDocumentArea && snapshots?.find(({ id }) => id == snapshotId)
    const detailLabel = isDocumentArea && isNil(viewId) ? detailLabels[detail] : null
    const areaLabel = snapshot?.title && isNil(viewId) ? null : areaLabels[area]
    const label = (view?.title && stripTags(view.title)) || (typeof detailLabel === 'string' ? detailLabel : areaLabel)

    return [label, snapshot?.title, projectTitle].filter((part) => typeof part === 'string' && part).join(' · ')
  }
)
