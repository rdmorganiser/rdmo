import React from 'react'
import PropTypes from 'prop-types'
import { useDispatch, useSelector } from 'react-redux'

import { deleteElement, storeElement, updateElement } from '../../actions/elementActions'
import useDeleteModal from '../../hooks/useDeleteModal'

import { BackButton, DeleteButton, SaveButton } from '../common/Buttons'
import { ReadOnlyIcon } from '../common/Icons'
import ViewInfo from '../info/ViewInfo'
import DeleteViewModal from '../modals/DeleteViewModal'

import Checkbox from './common/Checkbox'
import CodeMirror from './common/CodeMirror'
import LanguageTabs from './common/LanguageTabs'
import Number from './common/Number'
import Select from './common/Select'
import Text from './common/Text'
import Textarea from './common/Textarea'
import UriPrefix from './common/UriPrefix'

const EditView = ({ view }) => {
  const dispatch = useDispatch()

  const settings = useSelector((state) => state.settings)
  const groups = useSelector((state) => state.groups)
  const sites = useSelector((state) => state.sites)
  const { elementAction, catalogs } = useSelector((state) => state.elements)

  const updateView = (key, value) => dispatch(updateElement(view, {[key]: value}))
  const storeView = (back) => dispatch(storeElement('views', view, back))
  const deleteView = () => dispatch(deleteElement('views', view))

  const [showDeleteModal, openDeleteModal, closeDeleteModal] = useDeleteModal()

  const info = <ViewInfo view={view} />

  return (
    <div className="card card-tile">
      <div className="card-header sticky-top">
        <div className="d-flex flex-column flex-sm-row align-items-sm-center gap-2">
          <strong className="flex-grow-1 text-center text-sm-start">
            {view.id ? gettext('Edit view') : gettext('Create view')}
          </strong>
          <ReadOnlyIcon title={gettext('This view is read only')} show={view.read_only} />
          <BackButton />
          <SaveButton elementAction={elementAction} onClick={storeView} disabled={view.read_only} />
          <SaveButton elementAction={elementAction} onClick={storeView} disabled={view.read_only} back={true}/>
        </div>
      </div>

      {
        view.id && (
          <div className="card-body border-bottom">
            {info}
          </div>
        )
      }

      <div className="card-body pb-0">
        <div className="row">
          <div className="col-sm-6">
            <UriPrefix element={view} field="uri_prefix" onChange={updateView} />
          </div>
          <div className="col-sm-6">
            <Text element={view} field="uri_path" onChange={updateView} />
          </div>
        </div>

        <Textarea element={view} field="comment" rows={4} onChange={updateView} />

        <div className="row">
          <div className="col-sm-4">
            <Checkbox element={view} field="locked" onChange={updateView} />
          </div>
          <div className="col-sm-4">
            <Checkbox element={view} field="available" onChange={updateView} />
          </div>
          <div className="col-sm-4">
            <Number element={view} field="order" onChange={updateView} />
          </div>
        </div>

        <LanguageTabs render={
          (langCode) => (
            <>
              <Text element={view} field={`title_${langCode}`} onChange={updateView} />
              <Textarea element={view} field={`help_${langCode}`} rows={8} onChange={updateView} className="mb-0"/>
            </>
          )
        } />

        <Select element={view} field="catalogs" options={catalogs} onChange={updateView} isMulti />

        {
          settings.groups && (
            <Select element={view} field="groups" options={groups} onChange={updateView} isMulti />
          )
        }
        {
          settings.multisite && (
            <>
              <Select element={view} field="sites" options={sites} onChange={updateView} isMulti />
              <Select element={view} field="editors" options={sites} onChange={updateView} isMulti />
            </>
          )
        }

        <CodeMirror element={view} field="template" onChange={updateView} />
      </div>

      <div className="card-footer">
        <div className="d-flex flex-column flex-sm-row align-items-sm-center gap-2">
          {view.id && <DeleteButton onClick={openDeleteModal} disabled={view.read_only} />}
          <BackButton className="ms-sm-auto" />
          <SaveButton elementAction={elementAction} onClick={storeView} disabled={view.read_only} />
          <SaveButton elementAction={elementAction} onClick={storeView} disabled={view.read_only} back={true}/>
        </div>
      </div>

      {
        view.id && (
          <DeleteViewModal
            view={view} info={info} show={showDeleteModal}
            onClose={closeDeleteModal} onDelete={deleteView} />
        )
      }
    </div>
  )
}

EditView.propTypes = {
  view: PropTypes.object.isRequired
}

export default EditView
