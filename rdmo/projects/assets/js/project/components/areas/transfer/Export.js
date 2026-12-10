import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { isNil } from 'lodash'

import { Html } from 'rdmo/core/assets/js/components'

import { submitExport } from '../../../actions/exportActions'
import { navigateDashboard } from '../../../actions/navigationActions'

const Export = () => {
  const dispatch = useDispatch()

  const current = useSelector((state) => state.export.current)
  const executeScriptTags = useSelector(
    (state) => state.export.exportList?.[current?.key]?.execute_script_tags
  )
  const label = useSelector((state) => state.export.exportList?.[current?.key]?.label) ?? current?.key
  const description = useSelector((state) => state.export.exportList?.[current?.key]?.description)
  const isSubmitting = useSelector((state) => state.pending.items.includes('submitExport'))
  const previousLocation = useSelector((state) => state.previousLocation)

  const handleSubmit = (event) => {
    event.preventDefault()

    // the submitter adds the name of the clicked button, e.g. cancel, to the form data
    const formData = new FormData(event.target, event.nativeEvent.submitter)

    dispatch(submitExport(current.key, formData))
      .then((response) => {
        if (response?.success || response?.cancel || response?.location) {
          dispatch(navigateDashboard(response.location ?? previousLocation ?? { area: 'transfer' }))
        }
      })
  }

  // wait until the export is fetched
  return !isNil(current) && (
    <div className="project-export">
      <div className="d-flex justify-content-between align-items-center mb-5">
        <h1 className="mb-0">{label}</h1>
      </div>
      {
        description && <p className="text-muted mb-3">{description}</p>
      }
      <fieldset disabled={isSubmitting} onSubmit={handleSubmit}>
        <Html html={current.html} executeScriptTags={executeScriptTags} />
      </fieldset>
    </div>
  )
}

export default Export
