import React from 'react'
import { useSelector } from 'react-redux'
import { isEmpty } from 'lodash'

import { useConfig } from 'rdmo/core/assets/js/hooks'

import { useImportElements } from '../../hooks/useImportElements'
import filterElements from '../../utils/importFilters'

import ErrorsAggregated from './common/ErrorsAggregated'
import ImportFilters from './common/ImportFilters'
import ImportInfo from './common/ImportInfo'
import WarningsAggregated from './common/WarningsAggregated'

import ImportElement from './ImportElement'
import ImportSuccessElement from './ImportSuccessElement'


const Import = () => {
  const { file, elements, success } = useSelector((state) => state.imports)

  // the elements are already processed by processElementDiffs in the importsReducer
  const {
    createdElements,
    updatedElements,
    changedElements,
    importWarnings,
    importErrors
  } = useImportElements(elements)

  const [searchString] = useConfig('filter.import.elements.search', '')
  const [selectedUriPrefix] = useConfig('filter.import.elements.uri_prefix', '')
  const [selectFilterChanged] = useConfig('filter.import.elements.changed', false)

  const filteredElements = filterElements(elements, selectFilterChanged, selectedUriPrefix, searchString)

  return (
    <div className="card card-tile">
      <div className="card-header">
        <div className="card-header-import d-flex flex-column flex-sm-row align-items-sm-center gap-2">
          <div className="flex-grow-1 text-center text-sm-start">
            <strong>{gettext('Import from')}</strong> <code className="code-import">{file.name}</code>
          </div>

          <ImportInfo
            elementsLength={elements.length} createdLength={createdElements.length}
            updatedLength={updatedElements.length} changedLength={changedElements.length}
            warningsLength={importWarnings.length} errorsLength={importErrors.length}/>
        </div>
      </div>
      <div className="card-body">
        <ImportFilters
          elements={elements} changedElements={changedElements}
          filteredElements={filteredElements} success={success} />
        <WarningsAggregated elements={importWarnings} />
        <ErrorsAggregated elements={importErrors} />
      </div>
      {
        !isEmpty(filteredElements) && (
          <ul className="list-group list-group-flush border-top">
            {
              filteredElements.map((element, index) => {
                if (success) {
                  return <ImportSuccessElement key={index} element={element} />
                } else {
                  return <ImportElement key={index} element={element} />
                }
              })
            }
          </ul>
        )
      }
    </div>
  )
}

export default Import
