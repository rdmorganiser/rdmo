import React from 'react'
import PropTypes from 'prop-types'
import { isNil } from 'lodash'

import { getErrorMessage } from '../../../../../utils/question'

const QuestionError = ({ value }) => {
  return !isNil(value) && !isNil(value.error) && (
    <ul className="project-questionnaire-error list-unstyled mt-2 mb-0">
      <li className="text-danger">
        {getErrorMessage(value.error.errorType, value.error.errors, value.error.status)}
      </li>
    </ul>
  )
}

QuestionError.propTypes = {
  value: PropTypes.object
}

export default QuestionError
