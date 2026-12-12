import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { isEmpty, isNil } from 'lodash'

import { getErrorMessages } from 'rdmo/core/assets/js/utils/errors'

import Dropzone from 'rdmo/core/assets/js/components/Dropzone'
import Errors from 'rdmo/core/assets/js/components/Errors'

import { combineUploadAccept } from '../../common/utils/transfer'
import { navigateImport, navigateProjects, uploadImport } from '../actions/importActions'
import { selectCreateImports, selectFormImports, selectUploadImports } from '../selectors/imports'

import Tile from '../../common/components/Tile'

const Imports = () => {
  const dispatch = useDispatch()

  const { importList, uploadError } = useSelector((state) => state.import)

  // only plugins which can create projects are used here, plugins with upload are used
  // with the dropzone, the other plugins are opened directly
  const createImports = useSelector(selectCreateImports)
  const formImports = useSelector(selectFormImports)
  const uploadImports = useSelector(selectUploadImports)

  const handleUpload = (file) => {
    dispatch(uploadImport(file)).then((response) => {
      // the upload returns the key of the plugin, which accepted the file
      if (response?.key) {
        dispatch(navigateImport(response.key))
      }
    })
  }

  return (
    <div className="px-4 py-5">
      <div className="container gx-0">
        <Errors />
        <div className="projects-imports">
          <div className="d-flex align-items-center gap-3 mb-5">
            <h1 className="me-auto mb-0">{gettext('Import project')}</h1>
            <button type="button" className="link font-small" onClick={() => dispatch(navigateProjects())}>
              <i className="bi bi-arrow-left" aria-hidden="true"></i> {gettext('Back to projects')}
            </button>
          </div>

          {
            !isNil(importList) && (
              isEmpty(createImports) ? (
                <p className="text-secondary">{gettext('There are currently no imports available.')}</p>
              ) : (
                <div className="row">
                  {
                    formImports.map(([key, { label, description }]) => (
                      <Tile
                        key={key}
                        className="col-lg-4 mb-4"
                        title={label}
                        buttonLabel={gettext('Import')}
                        buttonClassName="btn-primary"
                        buttonIconClassName="bi bi-arrow-right"
                        onClick={() => dispatch(navigateImport(key))}
                      >
                        <p className="text-secondary">{description}</p>
                      </Tile>
                    ))
                  }
                  {
                    !isEmpty(uploadImports) && (
                      <Tile
                        className="col-lg-4 mb-4"
                        title={gettext('Upload')}
                      >
                        <p className="text-secondary">
                          {gettext('Import from a file, which is uploaded from your computer.')}
                        </p>
                        <Dropzone
                          label={gettext('Drop or select a file')}
                          acceptedTypes={combineUploadAccept(uploadImports)}
                          onDrop={handleUpload}
                        />
                        {
                          getErrorMessages(uploadError).map((message, index) => (
                            <div key={index} className="alert alert-danger mt-2 mb-0">{message}</div>
                          ))
                        }
                      </Tile>
                    )
                  }
                </div>
              )
            )
          }
        </div>
      </div>
    </div>
  )
}

export default Imports
