import React from 'react'
import PropTypes from 'prop-types'
import { isEmpty } from 'lodash'

import { useConfig, useConfigToggle } from 'rdmo/core/assets/js/hooks'

import { getUriPrefixes } from '../../../utils/filter'

import { FilterString, FilterUriPrefix } from '../../common/Filter'

const ImportFilters = ({ elements, changedElements, success = false, children }) => {
  const [filterString, setFilterString] = useConfig('filter.import.elements.search', '')
  const [filterUriPrefix, setFilterUriPrefix] = useConfig('filter.import.elements.uri_prefix', '')
  const [filterChanged, toggleFilterChanged] = useConfigToggle('filter.import.elements.changed')


  const filterCheckBoxText = interpolate(
    success ? (
      gettext('Show only created and changed elements (%s)')
    ) : gettext('Show only new and changed elements (%s)'),
    [changedElements.length]
  )

  return !isEmpty(elements) && (
    <>
      <div className="row mb-2">
        <div className={'col-sm-8'}>
          <FilterString
            value={filterString} onChange={setFilterString}
            label={gettext('Filter URI')} />
        </div>
        <div className="col-sm-4">
          <FilterUriPrefix
            value={filterUriPrefix}
            onChange={setFilterUriPrefix}
            options={getUriPrefixes(elements)} />
        </div>
      </div>
      {
        elements.length > 0 && (
          <div className="d-flex flex-column flex-sm-row align-items-sm-center justify-content-between gap-2">
            <div className="form-check mb-0">
              <input
                className="form-check-input" type="checkbox" id="import-filter-changed"
                checked={filterChanged} onChange={toggleFilterChanged} />
              <label className="form-check-label fw-normal" htmlFor="import-filter-changed">
                {filterCheckBoxText}
              </label>
            </div>
            <div className="d-flex flex-wrap gap-1">
              {children}
            </div>
          </div>
        )
      }
    </>
  )
}

ImportFilters.propTypes = {
  elements: PropTypes.array.isRequired,
  changedElements: PropTypes.array.isRequired,
  success: PropTypes.bool,
  children: PropTypes.node
}

export default ImportFilters
