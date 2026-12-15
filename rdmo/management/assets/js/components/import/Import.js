import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { isEmpty } from 'lodash'

import { useConfig } from 'rdmo/core/assets/js/hooks'

import { importElements, resetElements } from '../../actions/importActions'
import { useImportElements } from '../../hooks/useImportElements'
import filterElements from '../../utils/importFilters'

import ErrorsAggregated from './common/ErrorsAggregated'
import ImportButtons from './common/ImportButtons'
import ImportFilters from './common/ImportFilters'
import ImportInfo from './common/ImportInfo'
import ImportUriPrefix from './common/ImportUriPrefix'
import Success from './common/Success'
import WarningsAggregated from './common/WarningsAggregated'

import ImportElement from './ImportElement'
import ImportSuccessElement from './ImportSuccessElement'


const Import = () => {
  const dispatch = useDispatch()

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

  const count = elements.filter(e => e.import).length

  return (
    <div className="card card-tile">
      <div className="card-sticky">
        <div className="card-header">
          <div className="d-flex flex-column flex-sm-row align-items-sm-center gap-2">
            <div className="flex-grow-1 text-center text-sm-start">
              <strong>{gettext('Import from')}</strong> <code className="code-import">{file.name}</code>
            </div>
            <button type="button" className="btn btn-sm btn-light border" onClick={() => dispatch(resetElements())}>
              {gettext('Back')}
            </button>
            {
              !success && (
                <button
                  type="button" className="btn btn-sm btn-success" disabled={count === 0}
                  onClick={() => dispatch(importElements())}>
                  {interpolate(ngettext('Import one element', 'Import %s elements', count), [count])}
                </button>
              )
            }
          </div>
        </div>
        <div className="card-body">
          <ImportFilters elements={elements} changedElements={changedElements} success={success}>
            <ImportInfo
              elementsLength={elements.length}
              createdLength={createdElements.length}
              updatedLength={updatedElements.length}
              changedLength={changedElements.length}
              warningsLength={importWarnings.length}
              errorsLength={importErrors.length}
              shownLength={filteredElements.length}
              success={success}
            />
          </ImportFilters>
        </div>
        {
          !success && (
            <div className="card-body border-top">
              <div className="row g-2">
                <div className="col-sm-6">
                  <ImportButtons elements={elements} />
                </div>
                <div className="col-sm-6">
                  <ImportUriPrefix />
                </div>
              </div>
            </div>
          )
        }
      </div>
      {
        (success || !isEmpty(importWarnings) || !isEmpty(importErrors)) && (
          <div className="card-body border-top d-flex flex-column gap-2">
            <Success elements={elements} success={success} />
            <WarningsAggregated elements={importWarnings} />
            <ErrorsAggregated elements={importErrors} />
          </div>
        )
      }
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
