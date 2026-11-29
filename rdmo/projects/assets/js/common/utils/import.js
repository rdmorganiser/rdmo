import { isNil } from 'lodash'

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

// a value is only shown, if it can be imported and if it changes the current value
export const isShown = (value) => isImportable(value) && isChanged(value.current?.value_and_unit, value.value_and_unit)
