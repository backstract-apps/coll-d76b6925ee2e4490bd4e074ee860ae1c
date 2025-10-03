from pydantic import BaseModel,Field,field_validator

import datetime

import uuid

from typing import Any, Dict, List,Optional,Tuple

import re

class Users(BaseModel):
    id: int
    created_at: datetime.time
    username: str


class ReadUsers(BaseModel):
    id: int
    created_at: datetime.time
    username: str
    class Config:
        from_attributes = True


class Products(BaseModel):
    created_at: datetime.time
    products: str


class ReadProducts(BaseModel):
    created_at: datetime.time
    products: str
    class Config:
        from_attributes = True


class Orders(BaseModel):
    created_at: datetime.time
    user_id: int


class ReadOrders(BaseModel):
    created_at: datetime.time
    user_id: int
    class Config:
        from_attributes = True




class PostUsers(BaseModel):
    id: Optional[int]=None
    created_at: Optional[Any]=None
    username: Optional[str]=None

    class Config:
        from_attributes = True



class PostOrders(BaseModel):
    created_at: Optional[Any]=None
    user_id: Optional[int]=None

    class Config:
        from_attributes = True



class PutOrdersId(BaseModel):
    id: Optional[int]=None
    created_at: Optional[Any]=None
    user_id: Optional[int]=None
    product_id: Optional[int]=None

    class Config:
        from_attributes = True



class PutProductsId(BaseModel):
    id: Optional[int]=None
    created_at: Optional[Any]=None
    products: Optional[str]=None

    class Config:
        from_attributes = True



class PostProducts(BaseModel):
    created_at: Optional[Any]=None
    products: Optional[str]=None

    class Config:
        from_attributes = True



class PutUsersId(BaseModel):
    id: Optional[int]=None
    created_at: Optional[Any]=None
    username: Optional[str]=None

    class Config:
        from_attributes = True

