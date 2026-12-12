#include "StdAfx.h"
#include "GameLib/GameEventManager.h"

void initeventmgr()
{
	static PyMethodDef s_methods[] = 
	{
		{ NULL,						NULL,							NULL },
	};

	Py_InitModule("eventMgr", s_methods);
}