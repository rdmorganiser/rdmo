import React from 'react'
import PropTypes from 'prop-types'

import Link from 'rdmo/core/assets/js/components/Link'

const DownloadButton = ({ onDownload, label = gettext('Download') }) => (
  <Link className="text-nowrap" title={label} onClick={onDownload}>
    {label} <i className="bi bi-download ms-1" />
  </Link>
)

DownloadButton.propTypes = {
  onDownload: PropTypes.func.isRequired,
  label: PropTypes.string
}

export default DownloadButton
