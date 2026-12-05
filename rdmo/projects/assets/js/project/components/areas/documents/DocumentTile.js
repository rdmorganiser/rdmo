import React from 'react'
import PropTypes from 'prop-types'

import Html from 'rdmo/core/assets/js/components/Html'
import Img from 'rdmo/core/assets/js/components/Img'
import Truncate from 'rdmo/core/assets/js/components/Truncate'

import DownloadButton from './DownloadButton'
import DownloadDropdown from './DownloadDropdown'

const DocumentTile = ({ title, help, onClick, onExport, onDownload }) => (
  <div className="card card-tile cursor-pointer mb-4" onClick={onClick}>
    <div className="d-flex">
      <Img src="/core/img/document.png" className="document-img img-fluid" alt={gettext('Document image')} />
      <div className="card-body overflow-hidden">
        <div className="d-flex flex-column justify-content-center h-100 foo">
          <div>
            <h3 className="card-title mb-2">
              <Truncate text={<Html html={title} />} selector=".card-body" />
            </h3>
            <p className="card-text text-muted mb-2">
              <Truncate text={<Html html={help} />} selector=".card-body" />
            </p>
            {
              onDownload ? (
                <DownloadButton onDownload={onDownload} />
              ) : onExport && (
                <DownloadDropdown onExport={onExport} align="start" />
              )
            }
          </div>
        </div>
      </div>
    </div>
  </div>
)

DocumentTile.propTypes = {
  title: PropTypes.string.isRequired,
  help: PropTypes.string,
  onClick: PropTypes.func,
  onExport: PropTypes.func,
  onDownload: PropTypes.func
}

export default DocumentTile
