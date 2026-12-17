import { isNil } from 'lodash'

import { addToPending, removeFromPending } from 'rdmo/core/assets/js/actions/pendingActions'
import { serializeError } from 'rdmo/core/assets/js/utils/errors'

import { actions } from '../reducers/documentSlice'
import { projectId } from '../utils/meta'

import ProjectApi from '../api/ProjectApi'

export function fetchProjectViews() {
  return function (dispatch) {
    dispatch(addToPending('fetchProjectViews'))
    dispatch(actions.fetchProjectViewsInit())

    return ProjectApi.fetchProjectViews(projectId)
      .then(views => {
        dispatch(actions.fetchProjectViewsSuccess(views))
        return views
      })
      .catch(error => {
        dispatch(actions.fetchProjectViewsError(serializeError(error)))
      })
      .finally(() => dispatch(removeFromPending('fetchProjectViews')))
  }
}

export function fetchSendIssueAnswers() {
  return function (dispatch) {
    dispatch(addToPending('fetchSendIssueAnswers'))
    dispatch(actions.fetchSendIssueAnswersInit())

    return ProjectApi.fetchProjectAnswers(projectId)
      .then(answers => {
        dispatch(actions.fetchSendIssueAnswersSuccess(answers))
        return answers
      })
      .catch(error => {
        dispatch(actions.fetchSendIssueAnswersError(serializeError(error)))
      })
      .finally(() => dispatch(removeFromPending('fetchSendIssueAnswers')))
  }
}

export function fetchAnswers(snapshotId, params = {}) {
  const pendingId = isNil(snapshotId) ? 'fetchAnswers' : `fetchAnswers/${snapshotId}`

  return function (dispatch) {
    dispatch(addToPending(pendingId))
    dispatch(actions.fetchAnswersInit())

    return ProjectApi.fetchProjectAnswers(projectId, snapshotId, params)
      .then(view => {
        dispatch(removeFromPending(pendingId))
        dispatch(actions.fetchAnswersSuccess(view))
        return view
      })
      .catch(error => {
        dispatch(removeFromPending(pendingId))
        dispatch(actions.fetchAnswersError(serializeError(error)))
      })
  }
}

export function fetchQuestions(params = {}) {
  const pendingId = 'fetchQuestions'

  return function (dispatch) {
    dispatch(addToPending(pendingId))
    dispatch(actions.fetchQuestionsInit())

    return ProjectApi.fetchProjectQuestions(projectId, params)
      .then(view => {
        dispatch(removeFromPending(pendingId))
        dispatch(actions.fetchQuestionsSuccess(view))
        return view
      })
      .catch(error => {
        dispatch(removeFromPending(pendingId))
        dispatch(actions.fetchQuestionsError(serializeError(error)))
      })
  }
}

export function fetchView(snapshotId, viewId) {
  const pendingId = isNil(snapshotId) ? `fetchView/${viewId}` : `fetchView/${snapshotId}/${viewId}`

  return function (dispatch) {
    dispatch(addToPending(pendingId))
    dispatch(actions.fetchViewInit())

    return ProjectApi.fetchProjectView(projectId, snapshotId, viewId)
      .then(view => {
        dispatch(removeFromPending(pendingId))
        dispatch(actions.fetchViewSuccess(view))
      })
      .catch(error => {
        dispatch(removeFromPending(pendingId))
        dispatch(actions.fetchViewError(serializeError(error)))
      })
  }
}

export function fetchProjectFiles(snapshotId) {
  const pendingId = isNil(snapshotId) ? 'fetchProjectFiles' : `fetchProjectFiles/${snapshotId}`

  return function (dispatch) {
    dispatch(addToPending(pendingId))
    dispatch(actions.fetchProjectFilesInit())

    return ProjectApi.fetchProjectFiles(projectId, snapshotId)
      .then(files => {
        dispatch(removeFromPending(pendingId))
        dispatch(actions.fetchProjectFilesSuccess(files))
      })
      .catch(error => {
        dispatch(removeFromPending(pendingId))
        dispatch(actions.fetchProjectFilesError(serializeError(error)))
      })
  }
}

export function downloadAnswers(snapshotId, format, params = {}) {
  return function (dispatch, getState) {
    const display = (getState().settings.export_display ?? []).includes(format)

    dispatch(addToPending('downloadAnswers'))
    dispatch(actions.downloadAnswersInit())

    return ProjectApi.downloadProjectAnswers(projectId, snapshotId, format, params, display)
      .then(() => dispatch(actions.downloadAnswersSuccess()))
      .catch(error => dispatch(actions.downloadAnswersError(serializeError(error))))
      .finally(() => dispatch(removeFromPending('downloadAnswers')))
  }
}

export function downloadQuestions(format, params = {}) {
  return function (dispatch, getState) {
    const display = (getState().settings.export_display ?? []).includes(format)

    dispatch(addToPending('downloadQuestions'))
    dispatch(actions.downloadQuestionsInit())

    return ProjectApi.downloadProjectQuestions(projectId, format, params, display)
      .then(() => dispatch(actions.downloadQuestionsSuccess()))
      .catch(error => dispatch(actions.downloadQuestionsError(serializeError(error))))
      .finally(() => dispatch(removeFromPending('downloadQuestions')))
  }
}

export function downloadView(snapshotId, viewId, format) {
  return function (dispatch, getState) {
    const display = (getState().settings.export_display ?? []).includes(format)

    dispatch(addToPending('downloadView'))
    dispatch(actions.downloadViewInit())

    return ProjectApi.downloadProjectView(projectId, snapshotId, viewId, format, display)
      .then(() => dispatch(actions.downloadViewSuccess()))
      .catch(error => dispatch(actions.downloadViewError(serializeError(error))))
      .finally(() => dispatch(removeFromPending('downloadView')))
  }
}

export function clearCurrentView() {
  return actions.clearCurrentView()
}

export function setProjectAnswers(view) {
  return function (dispatch) {
    dispatch(actions.setProjectAnswers(view))
  }
}
