import React from 'react'
import PropTypes from 'prop-types'
import { isNil } from 'lodash'

import { getErrorMessages } from 'rdmo/core/assets/js/utils/errors'

const getMessage = (error) => {
  if (error?.errorType === 'ValidationError') {
    if (error.errors.conflict) {
      return gettext('This field could not be saved because someone else saved it while you were editing it.' +
                     ' You will need to reload the page to make changes,' +
                     ' but be aware that your input will be overwritten.')
    } else if (error.errors.quota) {
      return gettext('You have reached the file quota for this project.')
    } else {
      return getErrorMessages(error).join(' ')
    }
  } else if (error?.errorType === 'ApiError') {
    if (error.status === 404) {
      return gettext('This field could not be saved because someone else removed it while you were editing it.' +
                     ' To continue, you must reload the page, but be aware that your input will be lost.')
    } else {
      return error.errors.api
    }
  } else {
    return gettext('An unknown error has occurred. Please contact support.')
  }
}

const QuestionError = ({ value }) => {
  return !isNil(value) && !isNil(value.error) && (
    <ul className="list-unstyled mt-2 mb-0">
      <li className="text-danger">{getMessage(value.error)}</li>
    </ul>
  )
}

QuestionError.propTypes = {
  value: PropTypes.object
}

export default QuestionError
