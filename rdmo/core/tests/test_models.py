import pytest

from rdmo.core.models import TranslationMixin

boolean_toggle = (True, False)
test_languages = ('en', 'de', 'fr', 'it', 'es')

test_lang_mapper = {
    lang_code: {
        'title': f'title_lang{i}',
        'text': f'text_lang{i}',
    }
    for i, lang_code in enumerate(test_languages, start=1)
}


class TestTranslationModel(TranslationMixin):
    title_lang1 = 'title-1'
    title_lang2 = 'title-2'
    title_lang3 = 'title-3'
    title_lang4 = 'title-4'
    title_lang5 = 'title-5'

    text_lang1 = 'text-1'
    text_lang2 = 'text-2'
    text_lang3 = 'text-3'
    text_lang4 = 'text-4'
    text_lang5 = 'text-5'


@pytest.mark.parametrize('replace_missing_translation', boolean_toggle)
@pytest.mark.parametrize('test_language', test_languages)
def test_translationmixin_trans(settings, replace_missing_translation, test_language):
    settings.REPLACE_MISSING_TRANSLATION = replace_missing_translation

    settings.LANGUAGE_CODE = test_language
    instance = TestTranslationModel()
    # trans should return the correct value
    assert instance.trans('title') == getattr(instance, test_lang_mapper[settings.LANGUAGE_CODE]['title'])
    assert instance.trans('text') == getattr(instance, test_lang_mapper[settings.LANGUAGE_CODE]['text'])
    del instance


@pytest.mark.parametrize('replace_missing_translation', boolean_toggle)
@pytest.mark.parametrize('test_language', test_languages)
@pytest.mark.parametrize('empty_lang', test_languages)
def test_translationmixin_trans_empty_field(settings, replace_missing_translation, test_language, empty_lang):
    settings.REPLACE_MISSING_TRANSLATION = replace_missing_translation

    settings.LANGUAGE_CODE = test_language
    instance = TestTranslationModel()
    setattr(instance, test_lang_mapper[empty_lang]['title'], '')
    setattr(instance, test_lang_mapper[empty_lang]['text'], '')

    if settings.LANGUAGE_CODE == empty_lang:
        if settings.REPLACE_MISSING_TRANSLATION:
            # the fallback is the first language (in the order of settings.LANGUAGES) with a value
            other_lang = next(lang for lang in test_languages if lang != empty_lang)
            assert instance.trans('title') == getattr(instance, test_lang_mapper[other_lang]['title'])
            assert instance.trans('text') == getattr(instance, test_lang_mapper[other_lang]['text'])
        else:
            assert instance.trans('title') == ''
            assert instance.trans('text') == ''
    else:
        assert instance.trans('title') == getattr(instance, test_lang_mapper[settings.LANGUAGE_CODE]['title'])
        assert instance.trans('text') == getattr(instance, test_lang_mapper[settings.LANGUAGE_CODE]['text'])
    del instance


@pytest.mark.parametrize('replace_missing_translation', boolean_toggle)
@pytest.mark.parametrize('test_language', test_languages)
def test_translationmixin_trans_only_last_language(settings, replace_missing_translation, test_language):
    settings.REPLACE_MISSING_TRANSLATION = replace_missing_translation
    last_lang = test_languages[-1]

    settings.LANGUAGE_CODE = test_language
    instance = TestTranslationModel()
    for lang in test_languages:
        if lang != last_lang:
            setattr(instance, test_lang_mapper[lang]['title'], '')
            setattr(instance, test_lang_mapper[lang]['text'], '')

    if settings.LANGUAGE_CODE == last_lang or settings.REPLACE_MISSING_TRANSLATION:
        assert instance.trans('title') == getattr(instance, test_lang_mapper[last_lang]['title'])
        assert instance.trans('text') == getattr(instance, test_lang_mapper[last_lang]['text'])
    else:
        assert instance.trans('title') == ''
        assert instance.trans('text') == ''
    del instance
