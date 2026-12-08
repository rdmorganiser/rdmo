import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import classNames from 'classnames'
import { invert, isEmpty, isNil } from 'lodash'

import { useConfig } from 'rdmo/core/assets/js/hooks'

import Dropzone from 'rdmo/core/assets/js/components/Dropzone'
import Link from 'rdmo/core/assets/js/components/Link'
import Select from 'rdmo/core/assets/js/components/Select'

import { fetchElements } from '../../actions/elementActions'
import { uploadFile } from '../../actions/importActions'
import { elementModules, elementTypes } from '../../constants/elements'
import { getExportParams } from '../../utils/filter'
import { buildApiPath, buildPath } from '../../utils/location'

const navigation = {
  catalogs: gettext('Catalogs'),
  sections: gettext('Sections'),
  pages: gettext('Pages'),
  questionsets: gettext('Question sets'),
  questions: gettext('Questions'),
  attributes: gettext('Attributes'),
  optionsets: gettext('Option sets'),
  options: gettext('Options'),
  conditions: gettext('Conditions'),
  tasks: gettext('Tasks'),
  views: gettext('Views'),
}

const icons = {
  catalogs: 'book',
  sections: 'files',
  pages: 'file',
  questionsets: 'question-square',
  questions: 'question-circle',
  attributes: 'code-slash',
  optionsets: 'card-checklist',
  options: 'list-check',
  conditions: 'check-circle',
  tasks: 'exclamation-circle',
  views: 'file-earmark-text',
}

const ElementsSidebar = () => {
  const dispatch = useDispatch()

  const settings = useSelector((state) => state.settings)
  const { elementType, elementId, elementAction } = useSelector((state) => state.elements)
  const [filter] = useConfig(`filter.${elementType}`)

  const model = invert(elementTypes)[elementType]
  const exportUrl = isNil(elementId) ? (
    buildApiPath(elementModules[model], elementType, 'export')
  ) : buildApiPath(elementModules[model], elementType, elementId, 'export')
  const exportParams = (isNil(elementId) && elementAction != 'nested') ? getExportParams(filter) : ''

  const handleExport = (key) => {

    const getUrl = () => {
      let url = exportUrl

      if (key == 'xml') {
        url += '?'
      } else if (key == 'xml_full') {
        url += '?full=true'
      } else {
        url += `${key}?`
      }

      url += isEmpty(exportParams) ? '' : `&${exportParams}`

      return url
    }

    const a = document.createElement('a')
    a.href = getUrl()
    a.target = ['pdf', 'html'].includes(key) ? '_blank' : '_self'
    a.click()
  }

  const exportOptions = [
    { value: 'xml', label: gettext('XML') }
  ]

  if ([
    'catalogs', 'sections', 'pages', 'questionsets', 'questions', 'optionsets', 'conditions', 'tasks'
  ].includes(elementType)) {
    exportOptions.push(
      { value: 'xml_full', label: gettext('XML (full)') }
    )
  }

  if (elementType == 'attributes') {
    exportOptions.push(
      { value: 'csvcomma', label: gettext('CSV (comma separated)') },
      { value: 'csvsemicolon', label: gettext('CSV (semicolon separated)') }
    )
  }

  if (settings.export_formats) {
    exportOptions.push(...settings.export_formats.map(([key, label]) => (
      { value: key, label }
    )))
  }

  return (
    <div className="d-flex flex-column">
      <h2 className="d-none d-lg-inline px-3 mb-4">
        {gettext('Management')}
      </h2>

      <nav className="nav nav-pills nav-fill flex-column mb-4">
        {
          Object.entries(navigation).map(([et, label]) => (
            <Link
              key={et}
              href={buildPath(et)}
              className={classNames('nav-link text-start', { active: elementType === et })}
              onClick={() => dispatch(fetchElements(et))}>
              <div className="d-flex align-items-center gap-2">
                <i className={`bi bi-${icons[et]}`} aria-hidden="true" />
                <span className="d-none d-lg-inline">{label}</span>
              </div>
            </Link>
          ))
        }
      </nav>

      {
        // for now, import and export are not shown on smaller screens
      }

      <h3 className="d-none d-lg-inline px-3 my-2">
        {gettext('Export')}
      </h3>

      <p className="d-none d-lg-inline text-muted px-3 my-2">
        {gettext('Export all visible elements.')}
      </p>

      <div className="d-none d-lg-inline text-muted px-3 mb-4">
        <Select options={exportOptions} onChange={handleExport} placeholder={gettext('Select format ...')} />
      </div>

      <h3 className="d-none d-lg-inline px-3 mb-2">
        {gettext('Import')}
      </h3>

      <p className="d-none d-lg-inline text-muted px-3 mb-2">
        {gettext('Import an RDMO XML file.')}
      </p>

      <div className="d-none d-lg-inline px-3">
        <Dropzone
          label={gettext('Choose a file ...')}
          acceptedTypes={{'application/xml': ['.xml']}}
          onDrop={(file) => dispatch(uploadFile(file))}
        />
      </div>
    </div>
  )
}

export default ElementsSidebar
