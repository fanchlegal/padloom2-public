from fastapi import APIRouter, status

from schemas.block_library import (
    BlockLibraryCatalog,
    BlockLibraryCreate,
    BlockLibraryMove,
    BlockLibraryRead,
    BlockLibraryUpdate,
)
from services import block_library as block_library_service

router = APIRouter(prefix="/api/block-library", tags=["block-library"])


@router.get("", response_model=BlockLibraryCatalog)
def list_block_library() -> dict:
    return block_library_service.list_library()


@router.post("", response_model=BlockLibraryRead, status_code=status.HTTP_201_CREATED)
def create_block_library_entry(data: BlockLibraryCreate) -> dict:
    return block_library_service.create_library_block(data)


@router.post("/reload", response_model=BlockLibraryCatalog)
def reload_block_library() -> dict:
    return block_library_service.reload_library()


@router.get("/{kind}", response_model=BlockLibraryRead)
def get_block_library_entry(kind: str) -> dict:
    return block_library_service.get_library_block(kind)


@router.put("/{kind}", response_model=BlockLibraryRead)
def update_block_library_entry(kind: str, data: BlockLibraryUpdate) -> dict:
    return block_library_service.update_library_block(kind, data)


@router.post("/{kind}/personalize", response_model=BlockLibraryRead, status_code=status.HTTP_201_CREATED)
def personalize_block_library_entry(kind: str) -> dict:
    return block_library_service.personalize_library_block(kind)


@router.post("/{kind}/move", response_model=BlockLibraryRead)
def move_block_library_entry(kind: str, data: BlockLibraryMove) -> dict:
    return block_library_service.move_library_block(kind, data)


@router.delete("/{kind}", status_code=status.HTTP_204_NO_CONTENT)
def delete_block_library_entry(kind: str) -> None:
    block_library_service.delete_library_block(kind)
