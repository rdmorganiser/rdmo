import * as errorActions from 'rdmo/core/assets/js/actions/errorsActions'
import { addToPending, removeFromPending } from 'rdmo/core/assets/js/actions/pendingActions'
import { handleRedirect } from 'rdmo/core/assets/js/utils/api'

import { isCurrentExport } from '../../common/utils/transfer'
import { actions } from '../reducers/exportSlice'
import { projectId } from '../utils/meta'

import ProjectApi from '../api/ProjectApi'

export function fetchExports() {
  return function (dispatch) {
    dispatch(addToPending('fetchExports'))
    dispatch(errorActions.clearError('exports'))
    dispatch(actions.fetchExportsInit())

    return ProjectApi.fetchExports(projectId)
      .then(exportList => dispatch(actions.fetchExportsSuccess(exportList)))
      .catch(error => dispatch(errorActions.setError('exports', error, gettext('Exports'))))
      .finally(() => dispatch(removeFromPending('fetchExports')))
  }
}

export function fetchExport(key, snapshotId = null, params = {}) {
  return function (dispatch, getState) {
    dispatch(addToPending('fetchExport'))
    dispatch(errorActions.clearError('export'))
    dispatch(actions.fetchExportInit())

    return ProjectApi.fetchProjectExport(projectId, key, snapshotId, params)
      .then(response => {
        if (!isCurrentExport(getState().location, key, snapshotId)) {
          return
        }

        handleRedirect(response?.redirect_url)

        dispatch(actions.fetchExportSuccess({ key, ...response }))
        return response
      })
      .catch(error => {
        if (isCurrentExport(getState().location, key, snapshotId)) {
          dispatch(errorActions.setError('export', error, gettext('Export')))
        }
      })
      .finally(() => dispatch(removeFromPending('fetchExport')))
  }
}

export function downloadExport(key, snapshotId = null) {
  return function (dispatch, getState) {
    const exportFormat = getState().export.exportList?.[key]?.export_format
    const display = (getState().settings.export_display ?? []).includes(exportFormat)

    dispatch(addToPending('downloadExport'))
    dispatch(errorActions.clearError('export'))
    dispatch(actions.downloadExportInit())

    return ProjectApi.downloadProjectExport(projectId, key, snapshotId, display)
      .then(() => dispatch(actions.downloadExportSuccess()))
      .catch(error => dispatch(errorActions.setError('export', error, gettext('Export'))))
      .finally(() => dispatch(removeFromPending('downloadExport')))
  }
}

export function submitExport(key, snapshotId, formData) {
  return function (dispatch, getState) {
    if (getState().pending.items.includes('submitExport')) {
      return Promise.resolve()
    }

    dispatch(addToPending('submitExport'))
    dispatch(errorActions.clearError('export'))
    dispatch(actions.submitExportInit())

    let redirected = false

    return ProjectApi.submitProjectExport(projectId, key, snapshotId, formData)
      .then(response => {
        if (!isCurrentExport(getState().location, key, snapshotId)) {
          return
        }

        redirected = handleRedirect(response?.redirect_url)

        dispatch(actions.submitExportSuccess({ key, ...response }))
        return response
      })
      .catch(error => {
        if (isCurrentExport(getState().location, key, snapshotId)) {
          dispatch(errorActions.setError('export', error, gettext('Export')))
        }
      })
      .finally(() => {
        // while the browser is redirected (e.g. to authorize an external service), the export stays pending
        if (!redirected) {
          dispatch(removeFromPending('submitExport'))
        }
      })
  }
}
