from xml.dom.minidom import parseString

from django.http import HttpResponse

from .utils import get_content_disposition


class XMLResponse(HttpResponse):
    def __init__(self, xml, name=None):
        super().__init__(prettify_xml(xml), content_type='application/xml')
        if name:
            self['Content-Disposition'] = get_content_disposition(f'{name}.xml', 'xml')


def prettify_xml(xmlstring):
    xmlobj = parseString(xmlstring)
    return xmlobj.toprettyxml(
        indent='\t',
        newl='\n',
        encoding='UTF-8',
    )
