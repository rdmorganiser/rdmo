import { createSelector } from '@reduxjs/toolkit'

import { selectPermissions } from '../../common/selectors/permissions'

const selectExportList = (state) => state.export.exportList
const selectImportList = (state) => state.import.importList

// exports of the project
export const selectProjectExports = createSelector(
  [selectExportList, selectPermissions],
  (exportList, perms) => (
    perms.can_export_project ? Object.entries(exportList ?? {}) : []
  )
)

// exports which support snapshots
export const selectSnapshotExports = createSelector(
  [selectExportList, selectPermissions],
  (exportList, perms) => (
    perms.can_export_snapshot ? Object.entries(exportList ?? {}).filter(([, { snapshots }]) => snapshots) : []
  )
)

// imports which update the current project
export const selectUpdateImports = createSelector(
  [selectImportList, selectPermissions],
  (importList, perms) => (
    perms.can_import_project ? Object.entries(importList ?? {}).filter(([, { update }]) => update) : []
  )
)
