import { isEmpty, isNil } from 'lodash'

// combine the accepted file types of all upload plugins
export const combineUploadAccept = (uploadImports) => (
  uploadImports.reduce((accept, [, plugin]) => {
    Object.entries(plugin.accept).forEach(([mimeType, suffixes]) => {
      accept[mimeType] = [...new Set([...(accept[mimeType] ?? []), ...suffixes])]
    })
    return accept
  }, {})
)

// values for attributes, which are not available in this instance, cannot be imported and are not shown
export const isImportable = (value) => !isNil(value.attribute)

// the warnings and errors of an imported instance use its fields as keys, e.g. value.warnings.text,
// for a value, all messages are shown together, since there is only one field for each value
export const getMessages = (messages) => Object.values(messages ?? {}).flat()

// a field is only shown, if it changes the current value (or if there are warnings or errors for it)
export const showField = (changed, warnings, errors) => changed || !isEmpty(warnings) || !isEmpty(errors)

// a value is only shown, if it can be imported and if it is shown as a field
export const showValue = (value) => isImportable(value) && showField(
  value.changed,
  getMessages(value.warnings),
  getMessages(value.errors)
)

// the project section is only shown, if at least one of its fields is shown
export const showProject = (project) => (
  showField(
    project.changed?.title,
    project.warnings?.title, project.errors?.title
  ) ||
  showField(
    project.changed?.description,
    project.warnings?.description, project.errors?.description
  ) ||
  showField(
    project.changed?.catalog,
    project.warnings?.catalog, project.errors?.catalog
  )
)

// the response to an export request is ignored, if the user navigated to another export (or snapshot) in the meantime
export const isCurrentExport = (location, key, snapshotId) => (
  location.exportKey === key && (location.snapshotId ?? null) == (snapshotId ?? null)
)

// the response to an import request is ignored, if the user navigated to another import in the meantime
export const isCurrentImport = (location, key) => location.importKey === key
