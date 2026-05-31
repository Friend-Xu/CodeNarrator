"""Asset manifest model."""
from pydantic import BaseModel,Field
class AssetItem(BaseModel):
 asset_id:str=Field(description="Unique asset ID");step_ref:str=Field(description="Step reference");type:str=Field(default="screenshot");description:str=Field(description="What to capture");target_path:str=Field(description="File path");ready:bool=Field(default=False)
class AssetManifest(BaseModel):
 manifest_id:str=Field(default="assets_001");items:list[AssetItem]=Field(default_factory=list)
