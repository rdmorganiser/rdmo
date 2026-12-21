import { isEmpty } from 'lodash'

import { getErrorMessages } from 'rdmo/core/assets/js/utils/errors'

import { getSetId } from './set'

export const getQuestionTextId = (question, set) => (
  question.text && `question-text-${getSetId(set)}-${question.id}`
)

export const getQuestionHelpId = (question, set) => (
  `question-help-${getSetId(set)}-${question.id}`
)

export const getQuestionCheckboxId = (question, set, option) => (
  `checkbox-${getSetId(set)}-${question.id}-${option.id}`
)

export const hasAddValueHelp = (question, templates, readOnly) => (
  !readOnly &&
  !isEmpty(templates.project_questionnaire_add_value_help) &&
  question.is_collection &&
  question.widget_type != 'checkbox'
)

export const getErrorMessage = (errorType, errors, status) => {
  if (errorType === 'ValidationError') {
    if (errors?.conflict) {
      return gettext('This field could not be saved because someone else saved it while you were editing it.' +
                     ' You will need to reload the page to make changes,' +
                     ' but be aware that your input will be overwritten.')
    } else if (errors?.quota) {
      return gettext('You have reached the file quota for this project.')
    } else {
      return getErrorMessages({ errors }).join(' ')
    }
  } else if (errorType === 'ApiError') {
    if (status === 404) {
      return gettext('This field could not be saved because someone else removed it while you were editing it.' +
                     ' To continue, you must reload the page, but be aware that your input will be lost.')
    } else {
      return errors?.api
    }
  } else {
    return gettext('An unknown error has occurred. Please contact support.')
  }
}
