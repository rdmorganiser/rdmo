import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { isNil } from 'lodash'

import { Html } from 'rdmo/core/assets/js/components'

import { submitImport } from '../../../actions/importActions'
import { navigateDashboard } from '../../../actions/navigationActions'
import { fetchProject } from '../../../actions/projectActions'

import ImportPreview from '../../../../common/components/ImportPreview'

const Import = () => {
  const dispatch = useDispatch()

  const current = useSelector((state) => state.import.current)
  const label = useSelector((state) => state.import.importList?.[current?.key]?.label) ?? current?.key
  const description = useSelector((state) => state.import.importList?.[current?.key]?.description)
  const executeScriptTags = useSelector(
    (state) => state.import.importList?.[current?.key]?.execute_script_tags
  )
  const isSubmitting = useSelector((state) => state.pending.items.includes('submitImport'))
  const previousLocation = useSelector((state) => state.previousLocation)

  const handleResponse = (response) => {
    if (response?.success || response?.cancel || response?.location) {
      dispatch(fetchProject()).catch(() => {})
      dispatch(navigateDashboard(response.location ?? previousLocation ?? { area: 'dashboard' }))
    }
  }

  const handleSubmit = (event) => {
    event.preventDefault()

    // the submitter adds the name of the clicked button, e.g. cancel, to the form data
    const formData = new FormData(event.target, event.nativeEvent.submitter)

    dispatch(submitImport(current.key, formData)).then(handleResponse)
  }

  // the preview of the imported project is confirmed or cancelled
  const handleConfirm = (formData) => dispatch(submitImport(current.key, formData)).then(handleResponse)

  // wait until the import is fetched
  return !isNil(current) && (
    <div className="project-import">
      <div className="mb-5">
        <h1>{label}</h1>
      </div>
      {
        description && <p className="text-muted mb-3">{description}</p>
      }
      {
        current.html ? (
          <fieldset disabled={isSubmitting} onSubmit={handleSubmit}>
            <Html html={current.html} executeScriptTags={executeScriptTags} />
          </fieldset>
        ) : (
          current.values && (
            <ImportPreview project={current} onSubmit={handleConfirm} />
          )
        )
      }
    </div>
  )
}

export default Import
