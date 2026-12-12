import * as errorActions from 'rdmo/core/assets/js/actions/errorsActions'
import { addToPending, removeFromPending } from 'rdmo/core/assets/js/actions/pendingActions'

import { actions } from '../reducers/projectFieldsSlice'

import ProjectFieldApi from '../api/ProjectFieldApi'

export function fetchProjectFields() {
  const pendingId = 'fetchProjectFields'

  return function (dispatch) {
    dispatch(addToPending(pendingId))
    dispatch(fetchProjectFieldsInit())

    return ProjectFieldApi.fetchProjectFields()
      .then((projectFields) => dispatch(fetchProjectFieldsSuccess(projectFields)))
      .catch((errors) => dispatch(fetchProjectFieldsError(errors)))
      .finally(() => dispatch(removeFromPending(pendingId)))
  }
}

export function fetchProjectFieldsInit() {
  return errorActions.clearError('projectFields')
}

export function fetchProjectFieldsSuccess(projectFields) {
  return actions.fetchProjectFieldsSuccess(projectFields)
}

export function fetchProjectFieldsError(errors) {
  return errorActions.setError('projectFields', errors, gettext('Project fields'))
}
