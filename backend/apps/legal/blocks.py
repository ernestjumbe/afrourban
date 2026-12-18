"""StreamField blocks for legal page bodies."""

from wagtail import blocks

RICH_TEXT_FEATURES = ["bold", "italic", "link", "ol", "ul", "h3", "h4"]


class SectionBlock(blocks.StructBlock):
    """An anchored section, used to build a table of contents."""

    anchor = blocks.RegexBlock(
        regex=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        error_messages={"invalid": "Use lowercase letters, numbers and hyphens only."},
        help_text="URL fragment for this section, e.g. 'data-retention'.",
    )
    title = blocks.CharBlock(max_length=200)
    body = blocks.RichTextBlock(features=RICH_TEXT_FEATURES)

    class Meta:
        icon = "doc-full"
        label = "Section"


class LegalBodyBlock(blocks.StreamBlock):
    """Allowed blocks in a legal page body."""

    heading = blocks.CharBlock(max_length=200, icon="title")
    paragraph = blocks.RichTextBlock(features=RICH_TEXT_FEATURES)
    section = SectionBlock()
