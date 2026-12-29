"""Tests for the widget-aware data type filter."""

from nbconvert.filters.widgetsdatatypefilter import (
    WIDGET_STATE_MIMETYPE,
    WIDGET_VIEW_MIMETYPE,
    WidgetsDataTypeFilter,
)


def test_widget_metadata_without_state_falls_back_to_plain_text():
    """Google Colab saves the widget models without the "state" key (#1731)."""
    filter_ = WidgetsDataTypeFilter(
        notebook_metadata={
            "": {
                "widgets": {
                    WIDGET_STATE_MIMETYPE: {
                        "colab-widget-model": {
                            "model_module": "@jupyter-widgets/controls",
                            "model_module_version": "1.5.0",
                            "model_name": "HBoxModel",
                            "state": {},
                        }
                    }
                }
            }
        }
    )
    filter_.display_data_priority = [WIDGET_VIEW_MIMETYPE, "text/plain"]

    assert filter_(
        {
            WIDGET_VIEW_MIMETYPE: {"model_id": "colab-widget-model"},
            "text/plain": "widget fallback",
        }
    ) == ["text/plain"]


def test_widget_metadata_with_matching_state_prefers_widget_view():
    """Available widget state should still allow the widget view mimetype."""
    filter_ = WidgetsDataTypeFilter(
        notebook_metadata={
            "": {
                "widgets": {
                    WIDGET_STATE_MIMETYPE: {
                        "state": {
                            "available-widget-model": {},
                        },
                    }
                }
            }
        }
    )
    filter_.display_data_priority = [WIDGET_VIEW_MIMETYPE, "text/plain"]

    assert filter_(
        {
            WIDGET_VIEW_MIMETYPE: {"model_id": "available-widget-model"},
            "text/plain": "widget fallback",
        }
    ) == [WIDGET_VIEW_MIMETYPE]


def test_widget_without_notebook_metadata_uses_plain_text():
    filter_ = WidgetsDataTypeFilter()
    filter_.display_data_priority = [WIDGET_VIEW_MIMETYPE, "text/plain"]
    output = {WIDGET_VIEW_MIMETYPE: {"model_id": "missing"}, "text/plain": "slider"}
    assert filter_(output) == ["text/plain"]
