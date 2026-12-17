import React, { useEffect, useLayoutEffect, useRef, useState } from 'react'
import PropTypes from 'prop-types'
import classNames from 'classnames'
import { useDebouncedCallback } from 'use-debounce'
import { isNil, toString } from 'lodash'

import { getQuestionHelpId, getQuestionTextId } from '../../../../../utils/question'
import { isDefaultValue } from '../../../../../utils/value'

import Unit from './common/Unit'

const RangeInput = ({ question, value, currentSet, buttons, disabled, onChange }) => {
  const ref = useRef(null)

  const [inputValue, setInputValue] = useState('')
  const [sliderValue, setSliderValue] = useState('')

  useEffect(() => setInputValue(value.text), [value.text])
  useEffect(() => {
    if (!value.pending && !value.error) {
      setSliderValue(value.text)
    }
  }, [value.text, value.pending, value.error])

  useLayoutEffect(() => {
    if (ref.current) {
      const unitElement = ref.current.nextElementSibling
      const numberElement = unitElement.firstElementChild

      // Setup canvas for text measurement
      const canvas = document.createElement('canvas')
      const context = canvas.getContext('2d')
      context.font = window.getComputedStyle(ref.current).font || '14px Arial'

      let numberWidth
      if (isNil(question.maximum)) {
        numberWidth = 30 // fallback width for unknown max
      } else {
        const step = isNil(question.step) ? 1 : question.step
        const decimals = toString(step).split('.')[1]?.length || 0
        const maxString = toString(question.maximum.toFixed(decimals))
        numberWidth = context.measureText(maxString).width
      }

      numberWidth = Math.max(
        numberWidth,
        context.measureText(toString(question.minimum)).width,
        context.measureText(toString(question.maximum)).width
      )
      const unitWidth = context.measureText(question.unit ?? '').width
      const inputWidth = Math.ceil(numberWidth) + 28 // padding and number controls
      const totalWidth = Math.ceil(inputWidth + unitWidth + 8) // buffer

      numberElement.style.width = `${inputWidth}px`
      unitElement.style.flex = `0 0 ${totalWidth}px`
    }
  }, [question])

  const handleChange = useDebouncedCallback((value, text) => {
    onChange(value, { text, unit: question.unit, value_type: question.value_type })
  }, 500)

  const classnames = classNames('project-interview-input range-input', {
    'default': isDefaultValue(question, value)
  })

  return (
    <div className={classnames}>
      <input
        ref={ref}
        type="range"
        min={isNil(question.minimum) ? '0' : question.minimum}
        max={isNil(question.maximum) ? '100' : question.maximum}
        step={isNil(question.step) ? '1' : question.step}
        aria-labelledby={getQuestionTextId(question, currentSet)}
        aria-describedby={getQuestionHelpId(question, currentSet)}
        disabled={disabled}
        value={sliderValue}
        onChange={
          (event) => {
            setSliderValue(event.target.value)
            setInputValue(event.target.value)
            handleChange(value, event.target.value)
          }
        }
      />
      <div className="unit">
        <input
          type="text"
          className="form-control form-control-sm"
          inputMode="decimal"
          aria-labelledby={getQuestionTextId(question, currentSet)}
          aria-describedby={getQuestionHelpId(question, currentSet)}
          disabled={disabled}
          value={inputValue}
          onChange={
            (event) => {
              setInputValue(event.target.value)
              handleChange(value, event.target.value)
            }
          }
        />
        <Unit unit={question.unit} />
      </div>
      {buttons}
    </div>
  )
}

RangeInput.propTypes = {
  question: PropTypes.object.isRequired,
  value: PropTypes.object.isRequired,
  currentSet: PropTypes.object.isRequired,
  buttons: PropTypes.node.isRequired,
  disabled: PropTypes.bool.isRequired,
  onChange: PropTypes.func.isRequired,
}

export default RangeInput
