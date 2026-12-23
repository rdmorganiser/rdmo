import React from 'react'
import PropTypes from 'prop-types'

import Html from 'rdmo/core/assets/js/components/Html'
import Img from 'rdmo/core/assets/js/components/Img'
import Truncate from 'rdmo/core/assets/js/components/Truncate'

import { LocationLink } from '../../helper'

import DownloadDropdown from './DownloadDropdown'

const DocumentTile = ({ title, help, location, onExport }) => (
  <div className="card card-tile mb-4">
    <div className="d-flex">
      <Img src="/core/img/document.png" className="document-img img-fluid" alt={gettext('Document image')} />
      <div className="card-body overflow-hidden">
        <div className="d-flex flex-column justify-content-center h-100">
          <div>
            <h3 className="card-title mb-2">
              {/* the stretched-link makes the whole card clickable */}
              <Truncate
                text={
                  (
                    <LocationLink
                      title={title}
                      location={location}
                      className="stretched-link text-reset text-decoration-none"
                    >
                      <Html html={title} />
                    </LocationLink>
                  )
                }
              />
            </h3>
            <p className="card-text text-muted mb-2">
              <Truncate text={<Html html={help} />} />
            </p>
            {
              onExport && (
                // lift the dropdown above the stretched-link
                <div className="position-relative z-2">
                  <DownloadDropdown onExport={onExport} align="start" />
                </div>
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
  location: PropTypes.object.isRequired,
  onExport: PropTypes.func
}

export default DocumentTile
