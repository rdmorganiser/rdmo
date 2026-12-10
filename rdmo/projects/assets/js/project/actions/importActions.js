import * as errorActions from 'rdmo/core/assets/js/actions/errorsActions'
import { addToPending, removeFromPending } from 'rdmo/core/assets/js/actions/pendingActions'
import { handleRedirect } from 'rdmo/core/assets/js/utils/api'
import { serializeError } from 'rdmo/core/assets/js/utils/errors'

import { actions } from '../reducers/importSlice'
import { projectId } from '../utils/meta'

import ProjectApi from '../api/ProjectApi'

export function fetchImports() {
  return function (dispatch) {
    dispatch(addToPending('fetchImports'))
    dispatch(errorActions.clearError('imports'))
    dispatch(actions.fetchImportsInit())

    return ProjectApi.fetchImports(projectId)
      .then(importList => dispatch(actions.fetchImportsSuccess(importList)))
      .catch(error => dispatch(errorActions.setError('imports', error, gettext('Imports'))))
      .finally(() => dispatch(removeFromPending('fetchImports')))
  }
}

export function uploadImport(file) {
  return function (dispatch) {
    dispatch(addToPending('uploadImport'))
    dispatch(actions.uploadImportInit())

    return ProjectApi.uploadProjectImport(projectId, file)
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

    return ProjectApi.fetchProjectImport(projectId, key)
      .then(response => {
        // the user navigated to another import in the meantime, the response is ignored
        if (getState().location.importKey !== key) {
          return
        }

        handleRedirect(response?.redirect_url)

        dispatch(actions.fetchImportSuccess({ key, ...response }))
        return response
      })
      .catch(error => {
        if (getState().location.importKey === key) {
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

    return ProjectApi.submitProjectImport(projectId, key, formData)
      .then(response => {
        // the user navigated to another import in the meantime, the response is ignored
        if (getState().location.importKey !== key) {
          return
        }

        redirected = handleRedirect(response?.redirect_url)

        dispatch(actions.submitImportSuccess({ key, ...response }))
        return response
      })
      .catch(error => {
        if (getState().location.importKey === key) {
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
