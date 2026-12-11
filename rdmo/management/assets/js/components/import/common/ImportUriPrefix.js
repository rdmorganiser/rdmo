import React, { useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import isEmpty from 'lodash/isEmpty'
import isNil from 'lodash/isNil'

import { updateUriPrefix } from '../../../actions/importActions'

const ImportUriPrefix = () => {
  const dispatch = useDispatch()

  const settings = useSelector((state) => state.settings)

  const [uriPrefix, setUriPrefix] = useState('')
  const disabled = isNil(uriPrefix) || isEmpty(uriPrefix)

  const handleUpdateUriPrefix = () => {
    if (!disabled) {
      dispatch(updateUriPrefix(uriPrefix))
    }
  }

  return (
    <div className="input-group input-group-sm">
      <label className="input-group-text" htmlFor="import-uri-prefix">{gettext('URI prefix')}</label>
      <input
        type="text" className="form-control" id="import-uri-prefix"
        placeholder={gettext('Set URI prefix for all elements')}
        value={uriPrefix} onChange={event => setUriPrefix(event.target.value)} />

      <button
        type="button" className="btn btn-light border"
        title={gettext('Insert default URI Prefix')}
        aria-label={gettext('Insert default URI Prefix')}
        onClick={() => setUriPrefix(settings.default_uri_prefix)}>
        <span className="bi bi-magic"></span>
      </button>

      <button
        type="button" className="btn btn-primary" disabled={disabled}
        title={gettext('Set URI prefix for all elements')}
        aria-label={gettext('Set URI prefix for all elements')}
        onClick={handleUpdateUriPrefix}>
        <span className="bi bi-arrow-right"></span>
      </button>
    </div>
  )
}

export default ImportUriPrefix
