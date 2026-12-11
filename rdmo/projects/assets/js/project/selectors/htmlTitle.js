import { createSelector } from '@reduxjs/toolkit'
import { isNil } from 'lodash'

import { stripTags } from 'rdmo/core/assets/js/utils/html'

import { areaLabels } from '../utils/translations'

const detailLabels = {
  questions: gettext('Questions'),
  answers: gettext('Answers')
}

export const selectHtmlTitleParts = createSelector(
  [
    (state) => state.location,
    (state) => state.project.project?.title,
    (state) => state.document.views,
    (state) => state.snapshot.snapshots
  ],
  ({ area, detail, viewId, snapshotId }, projectTitle, views, snapshots) => {
    if (!area || !projectTitle) return []

    const areaLabel = areaLabels[area]
    if (area !== 'documents' && area !== 'snapshots') {
      return [areaLabel, projectTitle]
    }

    const snapshotTitle = snapshots?.find((snapshot) => snapshot.id == snapshotId)?.title

    if (!isNil(viewId)) {
      const view = views?.find((view) => view.id == viewId)
      const viewTitle = view?.title ? stripTags(view.title) : undefined
      return [viewTitle || areaLabel, snapshotTitle, projectTitle]
    }

    const detailLabel = detailLabels[detail]
    if (!isNil(detailLabel)) {
      return [detailLabel, snapshotTitle, projectTitle]
    }

    return [isNil(snapshotId) ? areaLabel : areaLabels.documents, snapshotTitle, projectTitle]
  }
)
