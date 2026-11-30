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

// a missing current value is treated like an empty one, so that empty imported values without a current
// value are not shown, but an empty imported value, which would overwrite a current value, is shown
export const isChanged = (currentValue, importedValue) => String(currentValue ?? '') !== String(importedValue ?? '')

// the warnings and errors of an imported instance use its fields as keys, e.g. value.warnings.text,
// for a value, all messages are shown together, since there is only one field for each value
export const getMessages = (messages) => Object.values(messages ?? {}).flat()

// a field is only shown, if it changes the current value (or if there are warnings or errors for it)
export const showField = (currentValue, importedValue, warnings, errors) => (
  isChanged(currentValue, importedValue) || !isEmpty(warnings) || !isEmpty(errors)
)

// a value is only shown, if it can be imported and if it is shown as a field
export const showValue = (value) => isImportable(value) && showField(
  value.current?.value_and_unit,
  value.value_and_unit,
  getMessages(value.warnings),
  getMessages(value.errors)
)

// the project section is only shown, if at least one of its fields is shown
export const showProject = (project) => (
  showField(
    project.current?.title, project.title,
    project.warnings?.title, project.errors?.title
  ) ||
  showField(
    project.current?.description, project.description,
    project.warnings?.description, project.errors?.description
  ) ||
  showField(
    project.current?.catalog?.title, project.catalog?.title,
    project.warnings?.catalog, project.errors?.catalog
  )
)
