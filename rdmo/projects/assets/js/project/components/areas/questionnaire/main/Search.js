import React from 'react'
import PropTypes from 'prop-types'
import { useSelector } from 'react-redux'
import AsyncSelect from 'react-select/async'
import classNames from 'classnames'
import { useDebouncedCallback } from 'use-debounce'
import { isEmpty, isNil, pick, truncate, uniqueId } from 'lodash'

import { debounceDelayShort } from 'rdmo/core/assets/js/utils/constants'

import ProjectApi from '../../../../api/ProjectApi'
import ValueApi from '../../../../api/ValueApi'

const Search = ({ question, attribute, values, errors, setValues, collection = false }) => {
  const page = useSelector((state) => state.questionnaire.page)

  const checkboxId = uniqueId('project-questionnaire-page-reuse-checkbox-')

  // create a key for the first AsyncSelect, to reset the loaded values when project or snapshot changes
  const key = (values.project ? values.project.id : '') + (values.snapshot ? '-all' : '')

  // compile a list of possible options to restrict the search
  // only for widgets with fixed options (checkbox, radio, and select) and
  // only include optionsets without provider
  const options = !isNil(question) && ['checkbox', 'radio', 'select'].includes(question.widget_type) ? (
    question.optionsets
      .filter(optionset => !optionset.has_provider)
      .flatMap(optionset => optionset.options.map(option => option.id))
  ) : []

  const handleLoadValues = useDebouncedCallback((search, callback) => {
    ValueApi.searchValues({
      attribute,
      set_attribute: page && page.is_collection && page.attribute,
      search,
      project: values.project ? values.project.id : '',
      snapshot: values.snapshot ? 'all' : '',
      collection,
      option: isEmpty(options) ? 'false' : options
    }).then(response => {
      if (collection) {
        // if the search component is used from QuestionReuseValues/CheckboxWidget
        // the list of values from the server needs to be reduced to show only one entry
        // for each set_prefix/set_index combination
        callback(response.reduce((collections, value) => {
          // look if a value for the same project/snapshot/set_prefix/set_index already exists in values_list
          const collection = isNil(collections) ? null : collections.find(v => (
            (v.project == value.project) &&
            (v.snapshot == value.snapshot) &&
            (v.set_prefix == value.set_prefix) &&
            (v.set_index == value.set_index)
          ))
          if (isNil(collection)) {
            // append the value
            return [...collections, { ...value, values: [value] }]
          } else {
            // update the value_title and the values array of the existing value
            collection.value_label += '; ' + value.value_label
            collection.values.push(value)
            return collections
          }
        }, []))
      } else {
        callback(response)
      }
    })
  }, debounceDelayShort)

  const handleLoadProjects = useDebouncedCallback((search, callback) => {
    ProjectApi.fetchProjects({ search })
      .then(response => callback(response.results.map(project => pick(project, 'id', 'title'))))
  }, debounceDelayShort)

  return (
    <div className="d-flex flex-column justify-content-between gap-2 mb-2">
      <AsyncSelect
        key={key}
        classNamePrefix="react-select"
        className={classNames('react-select', {'is-invalid': !isEmpty(errors)})}
        placeholder={gettext('Search for project or snapshot title, or answer ...')}
        noOptionsMessage={
          () => gettext(
            'No answers match your search.'
          )
        }
        loadingMessage={() => gettext('Loading ...')}
        options={[]}
        value={values.value}
        onChange={(value) => setValues({ ...values, value })}
        getOptionValue={(value) => value}
        getOptionLabel={(value) => value.value_label}
        formatOptionLabel={
          (value) => {
            const truncatedLabel = truncate(value.value_label, {'length': 256, 'omission': ' [...]'})

            return (
              <div>
                {gettext('Project')} <strong>{value.project_label}</strong>
                {
                  value.snapshot_label && (
                    <>
                      <span className="mx-1">&rarr;</span>
                      {gettext('Snapshot')} <strong>{value.snapshot_label}</strong>
                    </>
                  )
                }
                {
                  value.set_label && (
                    <>
                      <span className="mx-1">&rarr;</span>
                      {gettext('Tab')} <strong>{value.set_label}</strong>
                    </>
                  )
                }
                <span className="mx-1">&rarr;</span>
                {
                  isNil(page) ? <>{gettext('Tab')} <strong>{truncatedLabel}</strong></> : truncatedLabel
                }
              </div>
            )
          }
        }
        loadOptions={handleLoadValues}
        defaultOptions
        isClearable
        backspaceRemovesValue={true}
      />

      <AsyncSelect
        classNamePrefix="react-select"
        className={classNames('react-select', {'is-invalid': !isEmpty(errors)})}
        placeholder={gettext('Restrict the search to a particular project ...')}
        noOptionsMessage={
          () => gettext(
            'No projects matching your search.'
          )
        }
        loadingMessage={() => gettext('Loading ...')}
        options={[]}
        value={values.project}
        onChange={
          (project) => setValues({
            ...values,
            value: (isEmpty(project) || project == values.project) ? values.value : '',  // reset value
            project: project
          })
        }
        getOptionValue={(project) => project}
        getOptionLabel={(project) => project.title}
        loadOptions={handleLoadProjects}
        defaultOptions
        isClearable
        backspaceRemovesValue={true}
      />

      <div className="form-check form-switch mb-0">
        <input
          id={checkboxId}
          className="form-check-input"
          type="checkbox"
          role="switch"
          checked={values.snapshot}
          onChange={
            () => setValues({
              ...values,
              value: values.snapshot ? '' : values.value,  // reset value
              snapshot: !values.snapshot
            })
          }
        />
        <label className="form-check-label" htmlFor={checkboxId}>
          {gettext('Include snapshots in the search')}
        </label>
      </div>

      {
        errors && (
          <div className="invalid-feedback mt-0">
            {errors.map((error, index) => <div key={index}>{error}</div>)}
          </div>
        )
      }
    </div>
  )
}

Search.propTypes = {
  question: PropTypes.object,
  attribute: PropTypes.number.isRequired,
  setAttribute: PropTypes.number,
  values: PropTypes.object.isRequired,
  errors: PropTypes.array,
  setValues: PropTypes.func.isRequired,
  collection: PropTypes.bool
}

export default Search
