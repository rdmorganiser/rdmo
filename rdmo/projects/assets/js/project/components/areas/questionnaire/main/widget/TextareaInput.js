import React, { useEffect, useRef, useState } from 'react'
import PropTypes from 'prop-types'
import classNames from 'classnames'
import { useDebouncedCallback } from 'use-debounce'

import { debounceDelayLong } from 'rdmo/core/assets/js/utils/constants'

import useFocusEffect from '../../../../../hooks/useFocusEffect'
import { getQuestionHelpId, getQuestionTextId } from '../../../../../utils/question'
import { isDefaultValue } from '../../../../../utils/value'

import Unit from './common/Unit'

const TextareaInput = ({
  question, value, currentSet, buttons, disabled, onChange, debounce = true
}) => {
  const ref = useRef(null)

  const [inputValue, setInputValue] = useState('')

  useEffect(() => {setInputValue(value.text)}, [value.text])
  useFocusEffect(ref, value.focus)

  const handleChange = useDebouncedCallback((value, text) => {
    onChange(value, { text, unit: question.unit, value_type: question.value_type })
  }, debounce ? debounceDelayLong : 0)

  const classnames = classNames({
    'form-control': true,
    'default': isDefaultValue(question, value)
  })

  return (
    <div className="project-questionnaire-input textarea-input">
      <div className="buttons-wrapper">
        <textarea
          ref={ref}
          rows={6}
          className={classnames}
          disabled={disabled}
          aria-labelledby={getQuestionTextId(question, currentSet)}
          aria-describedby={getQuestionHelpId(question, currentSet)}
          value={inputValue}
          onChange={
            (event) => {
              setInputValue(event.target.value)
              handleChange(value, event.target.value)
            }
          }
        />
        {buttons}
      </div>
      <Unit unit={question.unit} />
    </div>
  )
}

TextareaInput.propTypes = {
  question: PropTypes.object.isRequired,
  value: PropTypes.object.isRequired,
  currentSet: PropTypes.object.isRequired,
  buttons: PropTypes.node,
  disabled: PropTypes.bool.isRequired,
  onChange: PropTypes.func.isRequired,
  debounce: PropTypes.bool,
}

export default TextareaInput
