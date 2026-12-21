import React, { useEffect, useState } from 'react'
import PropTypes from 'prop-types'
import { useDispatch } from 'react-redux'
import Select from 'react-select'
import AsyncSelect from 'react-select/async'
import CreatableAsyncSelect from 'react-select/async-creatable'
import CreatableSelect from 'react-select/creatable'
import classNames from 'classnames'
import { useDebouncedCallback } from 'use-debounce'
import { isEmpty, isNil } from 'lodash'

import { debounceDelayShort } from 'rdmo/core/assets/js/utils/constants'

import { updateValue } from '../../../../../actions/questionnaireActions'
import { projectId } from '../../../../../utils/meta'
import { getValueOption } from '../../../../../utils/options'
import { getQuestionTextId } from '../../../../../utils/question'
import { isDefaultValue } from '../../../../../utils/value'

import ProjectApi from '../../../../../api/ProjectApi'

import OptionHelp from './common/OptionHelp'
import OptionText from './common/OptionText'

import SelectValueContainer from './SelectValueContainer'

const SelectInput = ({ question, value, currentSet, options, buttons, creatable, disabled, onChange }) => {
  const dispatch = useDispatch()
  const [inputValue, setInputValue] = useState('')
  const [defaultValueOption, setDefaultValueOption] = useState(null)

  const handleChange = (option) => {
    if (isNil(option)) {
      setInputValue('')
      onChange(value, {})
    } else if (option.__isNew__ === true) {
      onChange(value, {
        text: option.value,
        unit: question.unit,
        value_type: question.value_type
      })
    } else {
      if (option.has_provider) {
        onChange(value, {
          external_id: option.id,
          text: option.text,
          unit: question.unit,
          value_type: question.value_type
        })
      } else {
        onChange(value, {
          option: option.id,
          unit: question.unit,
          value_type: question.value_type
        })
      }
    }
  }

  const loadOptions = (search, callback) => {
    // Updating "options" through the redux store is buggy, so we use AsyncSelect
    // and use a asynchronous callback to update the options in the select field.
    // Note that the "options" array in the component remains [].
    // This method is called either by handleLoadOptions when the user types in the async
    // component or by useEffect when the component is used with a default external_id.
    if (isEmpty(search)) {
      callback([])
    } else {
      Promise.all(question.optionsets.map((optionset) => {
        return ProjectApi.fetchOptions(projectId, optionset.id, search)
      })).then((results) => {
        const options = results.reduce((selectOptions, options) => {
          return [...selectOptions, ...options.map(option => ({...option, has_provider: true}))]
        }, [])

        callback(options)
      })
    }
  }

  const handleLoadOptions = useDebouncedCallback((searchText, callback) => {
    // use either the search text (typed by the user) or the text stored with the value
    // for when the select is opened.
    const search = searchText || value.text
    loadOptions(search, callback)
  }, debounceDelayShort)

  // handle default external ids by loading the options and setting a default value option
  useEffect(() => {
    setDefaultValueOption(null)

    if (isEmpty(value.text) && !isNil(value.external_id) && isDefaultValue(question, value)) {
      let pending = true
      loadOptions(value.external_id, (loadedOptions) => {
        const option = loadedOptions.find((o) => o.id === value.external_id)
        if (pending && !isNil(option)) {
          dispatch(updateValue(value, { text: option.text }, false))
          setDefaultValueOption(option)
        }
      })
      return () => { pending = false }
    }
  }, [value.id, value.external_id, value.text])

  const classnames = classNames({
    'react-select': true,
    'default': isDefaultValue(question, value)
  })

  const valueOption = defaultValueOption ?? getValueOption(options, value)

  const isAsync = question.optionsets.some((optionset) => optionset.has_search)

  const selectProps = {
    classNamePrefix: 'react-select',
    className: classnames,
    backspaceRemovesValue: false,
    autoFocus: value.focus,
    isDisabled: disabled,
    placeholder: gettext('Select ...'),
    'aria-labelledby': getQuestionTextId(question, currentSet),
    noOptionsMessage: () => gettext('No options found'),
    loadingMessage: () => gettext('Loading ...'),
    options: options,
    value: valueOption,
    inputValue: inputValue,
    onInputChange: setInputValue,
    onChange: handleChange,
    getOptionValue: (option) => option.id,
    getOptionLabel: (option) => option.text,
    formatOptionLabel: (option, { context }) => (
      (option.__isNew__ || isNil(option.id)) ? (
        // options created by the user (new or stored in value.text) are rendered as plain text
        <span className="project-questionnaire-select-option">{option.text}</span>
      ) : (
        <span className="project-questionnaire-select-option">
          <OptionText option={option} />
          {
            // the help is only shown in the open menu, not for the selected value in the closed select
            context === 'menu' && <OptionHelp option={option} />
          }
        </span>
      )
    ),
    components: { ValueContainer: SelectValueContainer }
  }

  const creatableProps = {
    getNewOptionData: (inputValue) => ({
      id: inputValue,
      value: inputValue,
      text: interpolate(gettext('Create "%s"'), [inputValue]),
      __isNew__: true
    })
  }

  return (
    <div className="project-questionnaire-input select-input">
      {
        creatable ? (
          isAsync ? (
            <CreatableAsyncSelect
              key={value.id} {...selectProps} {...creatableProps} loadOptions={handleLoadOptions} defaultOptions />
          ) : (
            <CreatableSelect key={value.id} {...selectProps} {...creatableProps} />
          )
        ) : (
          isAsync ? (
            <AsyncSelect key={value.id} {...selectProps} loadOptions={handleLoadOptions} defaultOptions />
          ) : (
            <Select key={value.id} {...selectProps} />
          )
        )
      }
      {buttons}
    </div>
  )
}

SelectInput.propTypes = {
  question: PropTypes.object.isRequired,
  value: PropTypes.object.isRequired,
  currentSet: PropTypes.object.isRequired,
  options: PropTypes.array.isRequired,
  buttons: PropTypes.node,
  creatable: PropTypes.bool,
  disabled: PropTypes.bool.isRequired,
  onChange: PropTypes.func.isRequired,
}

export default SelectInput
