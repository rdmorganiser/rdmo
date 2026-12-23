import { createSelector } from '@reduxjs/toolkit'
import { isEmpty } from 'lodash'

const selectImportList = (state) => state.import.importList

// the imports (as [key, plugin] entries), which can create projects, they are used on the projects page
export const selectCreateImports = createSelector(
  [selectImportList],
  (importList) => Object.entries(importList ?? {}).filter(([, { create }]) => create)
)

// the imports, which can create projects and use a form, they are opened directly
export const selectFormImports = createSelector(
  [selectCreateImports],
  (createImports) => createImports.filter(([, { upload }]) => !upload)
)

// the imports, which can create projects and use an upload, they share one dropzone
export const selectUploadImports = createSelector(
  [selectCreateImports],
  (createImports) => createImports.filter(([, { upload }]) => upload)
)

// if there are only imports with upload, their dropzone is shown in a modal instead of on the imports page
export const selectUploadOnly = createSelector(
  [selectCreateImports, selectUploadImports],
  (createImports, uploadImports) => !isEmpty(createImports) && uploadImports.length === createImports.length
)
