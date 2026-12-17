import React, { useEffect, useMemo, useRef, useState } from 'react'
import PropTypes from 'prop-types'
import { useDispatch, useSelector } from 'react-redux'
import AsyncSelect from 'react-select/async'
import { useDebouncedCallback } from 'use-debounce'
import { isNil, omitBy, pick } from 'lodash'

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

  const [enableParent, setEnableParent] = useState(!!project.parent)
  const [parentOptions, setParentOptions] = useState(() => {
    if (mode === 'edit' && project.parent) {
      return [{ value: project.parent, label: project.parent_title }]
    }
    return []
  })
  const [parentFetchError, setParentFetchError] = useState(null)

  // the project fields which were changed in this form, only those are sent to the server,
  // so that values changed elsewhere (e.g. in the interview) are not overwritten
  const changedFields = useRef(new Set())

  // when creating a project, the fields are initialized with the defaults of the questions
  useEffect(() => {
    if (mode !== 'create') return

    setFormData(currentFormData => ({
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
                  aria-label={gettext('Catalog help')}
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

    // for copy or update, only send the project fields which were actually changed in the form
    const changedFormData = {
      ...formData,
      fields: pick(formData.fields, [...changedFields.current])
    }

    if (mode === 'copy') {
      return dispatch(copyProject(currentProject.id, changedFormData))
    }

    const projectParent = project.parent ?? null
    const formDataParent = changedFormData.parent ?? null

    if (projectParent === formDataParent) {
      delete changedFormData.parent
    }

    return dispatch(updateProject(changedFormData))?.then((updatedProject) => {
      setFormData(currentFormData => ({
        ...currentFormData,
        fields: updateSavedFields(currentFormData.fields, changedFormData.fields, updatedProject.fields)
      }))
    })
  }

  const handleSaveError = error => {
    setBackendErrors(error?.errors ?? {})
  }

  const debouncedSaveShort = useDebouncedCallback(
    data => saveProject(data)?.catch(handleSaveError),
    debounceDelayShort
  )
  const debouncedSaveLong = useDebouncedCallback(
    data => saveProject(data)?.catch(handleSaveError),
    debounceDelayLong
  )

  const handleChange = (key, value) => {
    const updatedFormData = { ...formData, [key]: value }
    if (mode === 'create' && key === 'parent' && isNil(value)) {
      updatedFormData.importParent = false
    }
    setFormData(updatedFormData)

    if (submitMode !== 'auto') return

    // the payload contains the whole form, so a pending save with older data can be dropped
    if (key === 'description') {
      debouncedSaveShort.cancel()
      debouncedSaveLong(updatedFormData)
    } else {
      debouncedSaveLong.cancel()
      debouncedSaveShort(updatedFormData)
    }
  }

  const handleFieldChange = (key, value, attrs) => {
    const updatedFormData = {
      ...formData,
      fields: { ...formData.fields, [key]: ValueFactory.update({ ...value }, attrs) }
    }
    setFormData(updatedFormData)
    changedFields.current.add(key)

    if (submitMode !== 'auto') return

    // in the auto submit mode, the inputs from the interview are debounced, so the project is saved right away,
    // the payload contains the whole form, so pending saves with older data can be dropped
    debouncedSaveShort.cancel()
    debouncedSaveLong.cancel()
    saveProject(updatedFormData)?.catch(handleSaveError)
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
        help={<Template template="project_view_title_help" />}
        value={formData.title || ''}
        onChange={(value) => handleChange('title', value)}
        errors={errors.title}
        isDisabled={disabled}
      />

      <Textarea
        className="mb-3"
        label={gettext('Description')}
        help={<Template template="project_view_description_help" />}
        rows={4}
        value={formData.description || ''}
        onChange={(value) => handleChange('description', value)}
        errors={errors.description}
        isDisabled={disabled}
      />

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

      <div className="mb-3">
        <label>{gettext('Catalog')}</label>
        <div className="form-text mb-2"><Template template="project_view_catalog_help" /></div>
        {
          selectCatalog == 'select' ? (
            <Select
              placeholder={gettext('Select catalog')}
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
              <Template template="project_view_missing_catalog_info" />
            </div>
          )
        }

        {
          unavailableCatalog && !disabled && (
            <div className="form-text mt-2">
              <Template template="project_view_no_catalog_info" />
            </div>
          )
        }

        {
          errors.catalog?.map((err, i) => (
            <div key={i} className="text-danger mt-1">{err}</div>
          ))
        }
      </div>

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
          <Template template="project_view_parent_help" />
        </div>

        <AsyncSelect
          classNamePrefix="react-select"
          className="react-select"
          placeholder={gettext('Search projects ...')}
          noOptionsMessage={() => gettext('No projects matching your search.')}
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
