import { createSelector } from '@reduxjs/toolkit'

import { selectPermissions } from '../../common/selectors/permissions'

const selectExportList = (state) => state.export.exportList
const selectImportList = (state) => state.import.importList

// exports which are downloaded directly, they are shown in the documents area
export const selectDownloadExports = createSelector(
  [selectExportList, selectPermissions],
  (exportList, perms) => (
    perms.can_export_project ? Object.entries(exportList ?? {}).filter(([, { download }]) => download) : []
  )
)

// exports of snapshots, which are downloaded directly, they are shown in the documents area for a snapshot
export const selectSnapshotDownloadExports = createSelector(
  [selectExportList, selectPermissions],
  (exportList, perms) => (
    perms.can_export_snapshot ? (
      Object.entries(exportList ?? {}).filter(([, { download, snapshots }]) => download && snapshots)
    ) : []
  )
)

// exports which use a form, they are shown in the transfer area
export const selectFormExports = createSelector(
  [selectExportList, selectPermissions],
  (exportList, perms) => (
    perms.can_export_project ? Object.entries(exportList ?? {}).filter(([, { download }]) => !download) : []
  )
)

// imports which update the current project, they are shown in the transfer area
export const selectUpdateImports = createSelector(
  [selectImportList, selectPermissions],
  (importList, perms) => (
    perms.can_import_project ? Object.entries(importList ?? {}).filter(([, { update }]) => update) : []
  )
)
