import React, { useEffect, useLayoutEffect, useRef, useState } from 'react'
import PropTypes from 'prop-types'
import classNames from 'classnames'
import { useDebouncedCallback } from 'use-debounce'

import { debounceDelayShort } from 'rdmo/core/assets/js/utils/constants'

import useFocusEffect from '../../../../../hooks/useFocusEffect'
import { getQuestionHelpId, getQuestionTextId } from '../../../../../utils/question'
import { isDefaultValue } from '../../../../../utils/value'

import Unit from './common/Unit'

const TextInput = ({
  question, value, currentSet, disabled, onChange, buttons, debounce = true
}) => {
  const ref = useRef(null)
  const [inputValue, setInputValue] = useState('')

  useEffect(() => {setInputValue(value.text)}, [value.text])
  useFocusEffect(ref, value.focus)
  useLayoutEffect(() => {
    if (buttons && ref.current) {
      // add a right padding of the size of the buttons div, plus some space for the success indicator
      const buttonsWidth = ref.current.previousElementSibling.offsetWidth + 20
      ref.current.style.paddingRight = `${buttonsWidth}px`
    }
  }, [buttons])

  const handleChange = useDebouncedCallback((value, text) => {
    onChange(value, { text, unit: question.unit, value_type: question.value_type })
  }, debounce ? debounceDelayShort : 0)

  const classnames = classNames({
    'form-control': true,
    'default': isDefaultValue(question, value)
  })

  return (
    <div className="project-questionnaire-input text-input">
      <div className="buttons-wrapper">
        {buttons}
        <input
          ref={ref}
          type="text"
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
      </div>
      <Unit unit={question.unit} />
    </div>
  )
}

TextInput.propTypes = {
  question: PropTypes.object.isRequired,
  value: PropTypes.object.isRequired,
  currentSet: PropTypes.object.isRequired,
  disabled: PropTypes.bool,
  onChange: PropTypes.func.isRequired,
  debounce: PropTypes.bool,
  buttons: PropTypes.node
}

export default TextInput
