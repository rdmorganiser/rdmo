import * as errorActions from 'rdmo/core/assets/js/actions/errorsActions'
import { addToPending, removeFromPending } from 'rdmo/core/assets/js/actions/pendingActions'
import { handleRedirect } from 'rdmo/core/assets/js/utils/api'
import { serializeError } from 'rdmo/core/assets/js/utils/errors'

import { actions } from '../reducers/importSlice'
import { updateLocation } from '../utils/location'

import ProjectsApi from '../api/ProjectsApi'

export function navigate({ imports = false, importKey = null } = {}) {
  return function (dispatch) {
    // a single import is always shown below the imports
    const location = { imports: imports || Boolean(importKey), importKey }

    updateLocation(location)
    dispatch(actions.setLocation(location))
    dispatch(actions.clearUploadError())

    if (importKey) {
      dispatch(fetchImport(importKey))
    }
  }
}

export function navigateProjects() {
  return navigate()
}

export function navigateImports() {
  return navigate({ imports: true })
}

export function navigateImport(importKey) {
  return navigate({ imports: true, importKey })
}

export function fetchImports() {
  return function (dispatch) {
    dispatch(addToPending('fetchImports'))
    dispatch(errorActions.clearError('imports'))
    dispatch(actions.fetchImportsInit())

    return ProjectsApi.fetchImports()
      .then(importList => dispatch(actions.fetchImportsSuccess(importList)))
      .catch(error => dispatch(errorActions.setError('imports', error, gettext('Imports'))))
      .finally(() => dispatch(removeFromPending('fetchImports')))
  }
}

export function uploadImport(file) {
  return function (dispatch) {
    dispatch(addToPending('uploadImport'))
    dispatch(actions.uploadImportInit())

    return ProjectsApi.uploadImport(file)
      .then(response => {
        handleRedirect(response?.redirect_url)

        dispatch(actions.uploadImportSuccess())
        return response
      })
      .catch(error => dispatch(actions.uploadImportError(serializeError(error))))
      .finally(() => dispatch(removeFromPending('uploadImport')))
  }
}

export function fetchImport(key) {
  return function (dispatch, getState) {
    dispatch(addToPending('fetchImport'))
    dispatch(errorActions.clearError('import'))
    dispatch(actions.fetchImportInit())

    return ProjectsApi.fetchImport(key)
      .then(response => {
        // the user navigated to another import in the meantime, the response is ignored
        if (getState().import.importKey !== key) {
          return
        }

        handleRedirect(response?.redirect_url)

        dispatch(actions.fetchImportSuccess({ key, ...response }))
      })
      .catch(error => {
        if (getState().import.importKey === key) {
          dispatch(errorActions.setError('import', error, gettext('Import')))
        }
      })
      .finally(() => dispatch(removeFromPending('fetchImport')))
  }
}

export function submitImport(key, formData) {
  return function (dispatch, getState) {
    if (getState().pending.items.includes('submitImport')) {
      return Promise.resolve()
    }

    dispatch(addToPending('submitImport'))
    dispatch(errorActions.clearError('import'))
    dispatch(actions.submitImportInit())

    let redirected = false

    return ProjectsApi.submitImport(key, formData)
      .then(response => {
        // the user navigated to another import in the meantime, the response is ignored
        if (getState().import.importKey !== key) {
          return
        }

        redirected = handleRedirect(response?.redirect_url)

        dispatch(actions.submitImportSuccess({ key, ...response }))
        return response
      })
      .catch(error => {
        if (getState().import.importKey === key) {
          dispatch(errorActions.setError('import', error, gettext('Import')))
        }
      })
      .finally(() => {
        // while the browser is redirected (e.g. to authorize an external service), the import stays pending
        if (!redirected) {
          dispatch(removeFromPending('submitImport'))
        }
      })
  }
}

export function clearUploadError() {
  return actions.clearUploadError()
}
