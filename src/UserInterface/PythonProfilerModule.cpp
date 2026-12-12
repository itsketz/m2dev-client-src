#include "StdAfx.h"
#include "EterLib/Profiler.h"

void initProfiler()
{
	static PyMethodDef s_methods[] =
	{

		{ NULL,					NULL,						NULL		 },
	};

	Py_InitModule("profiler", s_methods);
}