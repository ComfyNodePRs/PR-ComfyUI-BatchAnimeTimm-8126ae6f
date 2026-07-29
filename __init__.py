from .nodes import BatchAnimeTimmTagger

NODE_CLASS_MAPPINGS = {
    "BatchAnimeTimmTagger": BatchAnimeTimmTagger,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "BatchAnimeTimmTagger": "📁 Batch AnimeTimm Tagger",
}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
