import React from 'react'
import PropTypes from 'prop-types'
import { useDispatch, useSelector } from 'react-redux'

import { LinkButton } from 'rdmo/core/assets/js/components'
import { selectReadOnly } from 'rdmo/projects/assets/js/common/selectors/permissions'

import { updateValue } from '../../../../../actions/questionnaireActions'
import { initRange } from '../../../../../utils/value'

const QuestionEraseValue = ({ question, value }) => {
  const dispatch = useDispatch()
  const readOnly = useSelector(selectReadOnly)
  const title = gettext('Erase input')

  const handleEraseValue = () => {
    if (question.widget_type == 'range') {
      initRange(question, {})
    }

    dispatch(updateValue(value, {}))
  }

  return !readOnly && !value.disabled && (
    <LinkButton
      className="question-erase-value-button"
      title={title}
      aria-label={title}
      onClick={handleEraseValue}
    >
      <i className="bi bi-eraser" aria-hidden="true"></i>
    </LinkButton>
  )
}

QuestionEraseValue.propTypes = {
  question: PropTypes.object.isRequired,
  value: PropTypes.object.isRequired,
}

export default QuestionEraseValue
