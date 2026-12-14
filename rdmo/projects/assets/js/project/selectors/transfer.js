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

export const selectTransferLabel = createSelector(
  [selectProjectExports, selectUpdateImports],
  (projectExports, updateImports) => {
    const hasExports = projectExports.length > 0
    const hasImports = updateImports.length > 0

    if (hasExports && hasImports) return gettext('Export / Import')
    if (hasExports) return gettext('Export')
    if (hasImports) return gettext('Import')
    return null
  }
)

// imports with upload, which update the current project, they share one dropzone
export const selectUploadImports = createSelector(
  [selectUpdateImports],
  (updateImports) => updateImports.filter(([, { upload }]) => upload)
)

// the parent import, it is only available (as update import), if the project has ancestors
export const selectParentImport = createSelector(
  [selectUpdateImports],
  (updateImports) => updateImports.find(([key]) => key === 'parent') ?? null
)
