#include "stdafx.h"
#include "GameLib/FlyingObjectManager.h"

void initfly()
{
	static PyMethodDef s_methods[] =
	{
		
		{ NULL,							NULL,							NULL         },
	};
	
	Py_InitModule("fly", s_methods);
}