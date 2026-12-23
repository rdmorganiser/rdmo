import React, { useEffect, useMemo, useRef, useState } from 'react'
import PropTypes from 'prop-types'
import { useDispatch, useSelector } from 'react-redux'
import AsyncSelect from 'react-select/async'
import { useDebouncedCallback } from 'use-debounce'
import { isNil, omitBy } from 'lodash'

import { Tooltip } from 'rdmo/core/assets/js/components'
import { debounceDelayLong, debounceDelayShort } from 'rdmo/core/assets/js/utils/constants'

import Input from 'rdmo/core/assets/js/components/forms/Input'
import Select from 'rdmo/core/assets/js/components/forms/Select'
import Textarea from 'rdmo/core/assets/js/components/forms/Textarea'
import Html from 'rdmo/core/assets/js/components/Html'
import Template from 'rdmo/core/assets/js/components/Template'

import {
  createFieldValue,
  flattenFieldErrors,
  isEmptyFieldValue,
  updateSavedFields
} from '../../../../common/utils/projectFields'
import { copyProject, createProject } from '../../../../projects/actions/projectsActions'
import { updateProject } from '../../../actions/projectActions'
import { useFieldErrors } from '../../../hooks'

import ProjectApi from '../../../api/ProjectApi'
import ValueFactory from '../../../factories/ValueFactory'

import ProjectField from './ProjectField'

const ProjectForm = ({
  catalogs: catalogsProp = null,
  disabled,
  formId = 'project-form',
  currentProject = null,
  mode = 'edit',
  onSave,
  submitMode = 'auto',
  titleInputRef
}) => {
  const dispatch = useDispatch()
  const [backendErrors, setBackendErrors] = useState({})
  const errors = useFieldErrors(backendErrors)
  const selectCatalog = useSelector((state) => state.settings?.project_select_catalog)
  const storeData = useSelector((state) => state.project)
  const projectFields = useSelector((state) => state.projectFields.projectFields)
  const parentImport = useSelector((state) => 'parent' in (state.import?.importList ?? {}))

  const project = mode === 'create' ? {} : currentProject ?? storeData?.project
  const catalogs = catalogsProp ?? storeData?.catalogs

  if (!project) return null

  const [formData, setFormData] = useState(() => (
    mode === 'create' ? { catalog: catalogs?.find(catalog => catalog.available)?.id } : project
  ))

  // the latest form data, so that a save which is started later (e.g. after a debounce or after a running
  // request) uses the current input and not the one from the render when the save was triggered
  const formDataRef = useRef(formData)

  // update the form data (in the state and in the ref)
  const updateFormData = (getFormData) => {
    formDataRef.current = getFormData(formDataRef.current)
    setFormData(formDataRef.current)
  }

  const [enableParent, setEnableParent] = useState(!!project.parent)
  const [parentOptions, setParentOptions] = useState(() => {
    if (mode === 'edit' && project.parent) {
      return [{ value: project.parent, label: project.parent_title }]
    }
    return []
  })
  const [parentFetchError, setParentFetchError] = useState(null)

  // in the auto submit mode, the project is pending while it is saved and dirty if the form was changed
  // in the meantime, in which case it is saved again with the id and updated timestamps from the response
  const isPending = useRef(false)
  const isDirty = useRef(false)

  // when creating a project, the fields are initialized with the defaults of the questions
  useEffect(() => {
    if (mode !== 'create') return

    updateFormData(currentFormData => ({
      ...currentFormData,
      fields: {
        ...Object.fromEntries(projectFields.map(({ key, question }) => [key, createFieldValue(question, true)])),
        ...currentFormData.fields
      }
    }))
  }, [mode, projectFields])

  useEffect(() => {
    if (mode !== 'copy') return
    if (!currentProject?.parent) return

    ProjectApi.fetchProject(currentProject.parent)
      .then(parent => {
        setParentOptions([{
          value: parent.id,
          label: parent.title
        }])
      })
      .catch(() => {
        setParentFetchError(interpolate(gettext('You do not have permission to use the original parent project "%s".'),
          [currentProject?.parent_title])
        )
      })
  }, [])

  const availableCatalogs = useMemo(() => (catalogs || []).filter(catalog => catalog.available), [catalogs])

  const [unavailableCatalog] = useState(() => {
    if (project.catalog == null) return null

    const isAvailable = mode !== 'edit' || availableCatalogs.some(
      catalog => catalog.id === project.catalog
    )

    return isAvailable ? null : {
      id: project.catalog,
      title: project.catalog_title,
      help: project.catalog_help
    }
  })

  const catalogOptions = (
    unavailableCatalog ? [unavailableCatalog, ...availableCatalogs] : availableCatalogs
  ).map(catalog => {
    const isDisabled = catalog.id === unavailableCatalog?.id

    return {
      value: catalog.id,
      isDisabled,
      label: catalog.title,
      formattedLabel: (
        <span className={isDisabled ? 'text-muted' : ''}>
          {catalog.title}{' '}
          {
            catalog.help && (
              <Tooltip title={<Html html={catalog.help} />} placement="right">
                <i
                  className="bi bi-info-circle ms-2 position-relative"
                  tabIndex={0}
                  role="img"
                  aria-label={gettext('Catalogue help')}
                  style={{ cursor: 'help' }}
                />
              </Tooltip>
            )
          }
        </span>
      )
    }
  })

  const saveProject = (formData) => {
    setBackendErrors({})

    if (mode === 'create') {
      const { importParent, ...data } = formData

      // when creating, only send the project fields which are not empty, so that no empty values are stored
      const createFormData = {
        ...data,
        fields: omitBy(data.fields, isEmptyFieldValue)
      }

      return dispatch(createProject(createFormData, importParent))
    }

    // for copy or update, send all project fields, except the ones which had no value when the form was
    // loaded and were not changed (null), since null would delete a value which was created elsewhere
    const currentFormData = {
      ...formData,
      fields: omitBy(formData.fields, isNil)
    }

    if (mode === 'copy') {
      return dispatch(copyProject(currentProject.id, currentFormData))
    }

    const projectParent = project.parent ?? null
    const formDataParent = currentFormData.parent ?? null

    if (projectParent === formDataParent) {
      delete currentFormData.parent
    }

    return dispatch(updateProject(currentFormData))?.then((updatedProject) => {
      // the user lost access to the project, since the parent was removed
      if (isNil(updatedProject)) return

      updateFormData(prevFormData => ({
        ...prevFormData,
        fields: updateSavedFields(prevFormData.fields, currentFormData.fields, updatedProject.fields)
      }))
    })
  }

  const handleSaveError = error => {
    setBackendErrors(error?.errors ?? {})
  }

  // save the project (in the auto submit mode), but only one request at a time
  const storeProject = () => {
    // if the project is currently saved, mark it as dirty, so that it is saved again when the request is done
    if (isPending.current) {
      isDirty.current = true
      return
    }

    const request = saveProject(formDataRef.current)
    if (!request) return

    isPending.current = true

    request
      .then(() => {
        // if the form was changed while the request was running, save it again
        isPending.current = false
        if (isDirty.current) {
          isDirty.current = false
          storeProject()
        }
      })
      .catch((error) => {
        isPending.current = false
        isDirty.current = false
        handleSaveError(error)
      })
  }

  const debouncedStoreShort = useDebouncedCallback(storeProject, debounceDelayShort)
  const debouncedStoreLong = useDebouncedCallback(storeProject, debounceDelayLong)

  const handleChange = (key, value) => {
    updateFormData(currentFormData => {
      const updatedFormData = { ...currentFormData, [key]: value }
      if (mode === 'create' && key === 'parent' && isNil(value)) {
        updatedFormData.importParent = false
      }
      return updatedFormData
    })

    if (submitMode !== 'auto') return

    // the payload contains the whole form, so a debounced save can be dropped
    if (key === 'description') {
      debouncedStoreShort.cancel()
      debouncedStoreLong()
    } else {
      debouncedStoreLong.cancel()
      debouncedStoreShort()
    }
  }

  const handleFieldChange = (key, value, attrs) => {
    // the value from the component might be outdated (e.g. from a debounced input), so the current value
    // is taken from the form data (with the id and updated timestamp of the last save) and only the attrs are used
    updateFormData(currentFormData => ({
      ...currentFormData,
      fields: {
        ...currentFormData.fields,
        [key]: ValueFactory.update({ ...(currentFormData.fields?.[key] ?? value) }, attrs)
      }
    }))

    if (submitMode !== 'auto') return

    // in the auto submit mode, the inputs from the questionnaire are debounced, so the project is saved right away,
    // the payload contains the whole form, so debounced saves can be dropped
    debouncedStoreShort.cancel()
    debouncedStoreLong.cancel()
    storeProject()
  }

  const handleSubmit = (e) => {
    e.preventDefault()
    saveProject({ ...formData })?.then(
      () => onSave?.(),
      handleSaveError
    )
  }

  const handleLoadProjects = useDebouncedCallback((search, callback) => {
    ProjectApi.fetchProjectsIndex({ search })
      .then(results => {
        const options = results
          .filter(p => mode !== 'edit' || p.id !== project.id)
          .map(project => ({
            value: project.id,
            label: project.title
          }))
        setParentOptions(options)
        callback(options)
      })
  }, debounceDelayShort)

  // Load parent options near the selected parent when available.
  const handleMenuOpen = () => {
    if (enableParent || submitMode === 'submit') {
      const params = { search: '', around: formData.parent ?? '' }
      ProjectApi.fetchProjectsIndex(params).then(results => {
        const options = results
          .filter(p => mode !== 'edit' || p.id !== project.id)
          .map(p => ({ value: p.id, label: p.title }))
        if (project.parent && !options.some(opt => opt.value === formData.parent)) {
          options.unshift({
            value: project.parent,
            label: project.parent_title
          })
        }
        setParentOptions(options)
      })
    }
  }

  return (
    <form id={formId} onSubmit={submitMode === 'submit' ? handleSubmit : undefined}>
      <Input
        className="mb-3"
        inputRef={titleInputRef}
        label={gettext('Title')}
        help={<Template template="project_information_title_help" />}
        helpPosition="top"
        value={formData.title || ''}
        onChange={(value) => handleChange('title', value)}
        errors={errors.title}
        isDisabled={disabled}
      />

      <Textarea
        className="mb-3"
        label={gettext('Description')}
        help={<Template template="project_information_description_help" />}
        helpPosition="top"
        rows={4}
        value={formData.description || ''}
        onChange={(value) => handleChange('description', value)}
        errors={errors.description}
        isDisabled={disabled}
      />

      <div className="mb-3">
        <label>{gettext('Catalogue')}</label>
        <div className="form-text mb-2"><Template template="project_information_catalog_help" /></div>
        {
          selectCatalog == 'select' ? (
            <Select
              placeholder={gettext('Select catalogue')}
              isClearable={false}
              isDisabled={disabled}
              options={catalogOptions}
              formatOptionLabel={(option) => option.formattedLabel}
              value={formData.catalog}
              onChange={(value) => handleChange('catalog', value)}
            />
          ) : (
            catalogOptions.map((opt) => (
              <div key={opt.value} className="form-check">
                <input
                  type="radio"
                  className="form-check-input"
                  id={`${formId}-catalog-${opt.value}`}
                  name="catalog"
                  value={opt.value}
                  checked={formData.catalog === opt.value}
                  onChange={(e) => handleChange('catalog', Number(e.target.value))}
                  disabled={disabled || opt.isDisabled}
                />
                <label className="form-check-label" htmlFor={`${formId}-catalog-${opt.value}`}>
                  {opt.label}
                </label>
              </div>
            ))
          )
        }

        {
          mode === 'edit' && isNil(project.catalog) && !disabled && (
            <div className="form-text mt-2">
              <Template template="project_information_catalog_missing_warning" />
            </div>
          )
        }

        {
          unavailableCatalog && !disabled && (
            <div className="form-text mt-2">
              <Template template="project_information_catalog_unavailable_warning" />
            </div>
          )
        }

        {
          errors.catalog?.map((err, i) => (
            <div key={i} className="text-danger mt-1">{err}</div>
          ))
        }
      </div>

      {
        projectFields.map(({ key, question }) => (
          <ProjectField
            key={key}
            className="mb-3"
            question={question}
            value={formData.fields?.[key] ?? createFieldValue(question)}
            disabled={!!disabled}
            debounce={submitMode === 'auto'}
            errors={flattenFieldErrors(errors.fields?.[0]?.[key])}
            onChange={(value, attrs) => handleFieldChange(key, value, attrs)}
          />
        ))
      }

      <div>
        {
          submitMode === 'auto' && (
            <div className="form-check form-switch">
              <input
                type="checkbox"
                className="form-check-input"
                id="parentToggle"
                checked={enableParent}
                disabled={disabled}
                onChange={(e) => setEnableParent(e.target.checked)}
              />
              <label className="form-label fw-bold m-0" htmlFor="parentToggle">
                {gettext('Select parent project')}
              </label>
            </div>
          )
        }
        {
          submitMode == 'submit' && (
            <label className="form-label" htmlFor="parentToggle">
              {gettext('Select parent project')}
            </label>
          )
        }
        <div className="form-text mb-2">
          <Template template="project_information_parent_help" />
        </div>

        <AsyncSelect
          classNamePrefix="react-select"
          className="react-select"
          placeholder={gettext('Search projects ...')}
          noOptionsMessage={() => gettext('No projects match your search.')}
          loadingMessage={() => gettext('Loading ...')}
          defaultOptions={parentOptions}
          value={parentOptions.find(p => p.value === formData.parent) || null}
          onChange={(option) => handleChange('parent', option ? option.value : null)}
          getOptionValue={(project) => project.value}
          getOptionLabel={(project) => project.label}
          isDisabled={(!enableParent && submitMode === 'auto') || disabled}
          loadOptions={handleLoadProjects}
          onMenuOpen={handleMenuOpen}
          isClearable
          backspaceRemovesValue={true}
        />

        {
          errors.parent?.map((err, i) => (
            <div key={i} className="text-danger mt-1">{err}</div>
          ))
        }

        {
          parentFetchError && (
            <div className="text-danger mt-1">
              {parentFetchError}
            </div>
          )
        }
        {
          mode === 'create' && parentImport && (
            <div className="form-check mt-2">
              <input
                type="checkbox"
                className="form-check-input"
                id={`${formId}-importParent`}
                checked={!!formData.importParent}
                onChange={(e) => handleChange('importParent', e.target.checked)}
                disabled={disabled || isNil(formData.parent)}
              />
              <label
                className={`form-check-label ${isNil(formData.parent) ? 'text-muted' : ''}`}
                htmlFor={`${formId}-importParent`}
              >
                {gettext('Import answers from parent project')}
              </label>
            </div>
          )
        }
      </div>
    </form >
  )
}

ProjectForm.propTypes = {
  catalogs: PropTypes.array,
  disabled: PropTypes.bool,
  formId: PropTypes.string,
  currentProject: PropTypes.object,
  mode: PropTypes.oneOf(['edit', 'copy', 'create']),
  onSave: PropTypes.func,
  submitMode: PropTypes.oneOf(['auto', 'submit']),
  titleInputRef: PropTypes.object,
}

export default ProjectForm
