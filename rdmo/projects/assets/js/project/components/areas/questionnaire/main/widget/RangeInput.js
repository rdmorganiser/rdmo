import React, { useEffect, useLayoutEffect, useRef, useState } from 'react'
import PropTypes from 'prop-types'
import classNames from 'classnames'
import { useDebouncedCallback } from 'use-debounce'
import { isNil, toString } from 'lodash'

import { debounceDelayShort } from 'rdmo/core/assets/js/utils/constants'

import { getQuestionHelpId, getQuestionTextId } from '../../../../../utils/question'
import { isDefaultValue } from '../../../../../utils/value'

import Unit from './common/Unit'

const RangeInput = ({
  question, value, currentSet, buttons, disabled, onChange, debounce = true
}) => {
  const ref = useRef(null)
  const sliderRef = useRef(null)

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
      const inputWidth = Math.ceil(numberWidth) + 28 // padding and buffer
      ref.current.style.width = `${inputWidth}px`
    }
  }, [question])

  const handleChange = useDebouncedCallback((value, text, fromNumberInput = false) => {
    let savedText = text

    if (fromNumberInput) {
      if (ref.current?.value !== text) {
        return
      }

      const slider = sliderRef.current
      const number = Number(text)
      if (number >= Number(slider.min) && number <= Number(slider.max)) {
        // Use the browser's step rounding without moving the slider before the save succeeds.
        const snappedSlider = slider.cloneNode()
        snappedSlider.value = text
        if (snappedSlider.valueAsNumber !== number) {
          savedText = snappedSlider.value
          setInputValue(savedText)
        }
      }
    }

    onChange(value, { text: savedText, unit: question.unit, value_type: question.value_type })
  }, debounce ? debounceDelayShort : 0)

  const classnames = classNames('project-questionnaire-input range-input', {
    'default': isDefaultValue(question, value)
  })

  return (
    <div className={classnames}>
      <input
        ref={sliderRef}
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
      <input
        ref={ref}
        type="number"
        className="range-input-number form-control form-control-sm flex-shrink-0 align-self-center"
        step="any"
        aria-labelledby={getQuestionTextId(question, currentSet)}
        aria-describedby={getQuestionHelpId(question, currentSet)}
        disabled={disabled}
        value={inputValue}
        onChange={
          (event) => {
            const text = event.target.value
            setInputValue(text)
            // Browsers can expose an incomplete number as empty, which would clear the saved answer.
            if (text !== '') {
              handleChange(value, text, true)
            }
          }
        }
        onBlur={
          (event) => {
            if (event.target.value === '') {
              setInputValue(sliderValue)
              if (value.error?.errorType === 'ValidationError' && value.error.errors?.text) {
                handleChange.cancel()
                onChange(value, { text: sliderValue, error: null }, false)
              }
            }
          }
        }
      />
      <Unit unit={question.unit} />
      {buttons}
    </div>
  )
}

RangeInput.propTypes = {
  question: PropTypes.object.isRequired,
  value: PropTypes.object.isRequired,
  currentSet: PropTypes.object.isRequired,
  buttons: PropTypes.node,
  disabled: PropTypes.bool.isRequired,
  onChange: PropTypes.func.isRequired,
  debounce: PropTypes.bool,
}

export default RangeInput
