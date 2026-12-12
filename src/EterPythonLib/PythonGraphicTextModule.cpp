#include "StdAfx.h"

bool PyTuple_GetTextInstance(PyObject* poArgs, int pos, CGraphicTextInstance** ppTextInstance)
{
	unsigned long long handle;
	if (!PyTuple_GetUnsignedLongLong(poArgs, pos, &handle))
		return false;

	if (!handle)
		return false;

	*ppTextInstance=(CGraphicTextInstance*)handle;	

	return true;
}

PyObject* grpTextGenerate(PyObject* poSelf, PyObject* poArgs)
{
	CGraphicTextInstance * pTextInstance = CGraphicTextInstance::New();
	return Py_BuildValue("K", pTextInstance);
}

PyObject* grpTextSetPosition(PyObject* poSelf, PyObject* poArgs)
{
	CGraphicTextInstance* pTextInstance;
	if (!PyTuple_GetTextInstance(poArgs, 0, &pTextInstance))
		return Py_BuildException();

	int ix;
	if (!PyTuple_GetInteger(poArgs, 1, &ix))
		return Py_BuildException();
	int iy;
	if (!PyTuple_GetInteger(poArgs, 2, &iy))
		return Py_BuildException();

	pTextInstance->SetPosition((float) ix, (float) iy);
	return Py_BuildNone();
}

PyObject* grpTextSetText(PyObject* poSelf, PyObject* poArgs)
{
	CGraphicTextInstance* pTextInstance;
	if (!PyTuple_GetTextInstance(poArgs, 0, &pTextInstance))
		return Py_BuildException();

	char* szText;
	if (!PyTuple_GetString(poArgs, 1, &szText))
		return Py_BuildException();

	pTextInstance->SetValue(szText);
	return Py_BuildNone();
}

PyObject* grpTextOutline(PyObject* poSelf, PyObject* poArgs)
{
	CGraphicTextInstance* pTextInstance;
	if (!PyTuple_GetTextInstance(poArgs, 0, &pTextInstance))
		return Py_BuildException();

	bool bValue;
	if (!PyTuple_GetBoolean(poArgs, 1, &bValue))
		return Py_BuildException();

	pTextInstance->SetOutline(bValue);
	return Py_BuildNone();
}

PyObject* grpTextSetFontName(PyObject* poSelf, PyObject* poArgs)
{
	CGraphicTextInstance* pTextInstance;
	if (!PyTuple_GetTextInstance(poArgs, 0, &pTextInstance))
		return Py_BuildException();

	char* szFontName;
	if (!PyTuple_GetString(poArgs, 1, &szFontName))
		return Py_BuildException();

	std::string stFontName = szFontName;
	stFontName += ".fnt";

	CResource* pResource = CResourceManager::Instance().GetResourcePointer(stFontName.c_str());
	pTextInstance->SetTextPointer(static_cast<CGraphicText*>(pResource));
	return Py_BuildNone();
}

PyObject* grpTextSetFontColor(PyObject* poSelf, PyObject* poArgs)
{
	CGraphicTextInstance* pTextInstance;
	if (!PyTuple_GetTextInstance(poArgs, 0, &pTextInstance))
		return Py_BuildException();

	if (2 == PyTuple_Size(poArgs))
	{
		int iColor;
		if (!PyTuple_GetInteger(poArgs, 1, &iColor))
			return Py_BuildException();
		pTextInstance->SetColor(DWORD(iColor));
	}
	else if (4 == PyTuple_Size(poArgs))
	{
		float fRed;
		if (!PyTuple_GetFloat(poArgs, 1, &fRed))
			return Py_BuildException();
		float fGreen;
		if (!PyTuple_GetFloat(poArgs, 2, &fGreen))
			return Py_BuildException();
		float fBlue;
		if (!PyTuple_GetFloat(poArgs, 3, &fBlue))
			return Py_BuildException();
		pTextInstance->SetColor(fRed, fGreen, fBlue);
	}
	else
	{
		return Py_BuildException();
	}

	return Py_BuildNone();
}


PyObject* grpSetHorizontalAlign(PyObject* poSelf, PyObject* poArgs)
{
	CGraphicTextInstance* pTextInstance;
	if (!PyTuple_GetTextInstance(poArgs, 0, &pTextInstance))
		return Py_BuildException();

	int iAlign;
	if (!PyTuple_GetInteger(poArgs, 1, &iAlign))
		return Py_BuildException();

	pTextInstance->SetHorizonalAlign(iAlign);
	return Py_BuildNone();
}

PyObject* grpGetSplitingTextLineCount(PyObject* poSelf, PyObject* poArgs)
{
	char * szText;
	if (!PyTuple_GetString(poArgs, 0, &szText))
		return Py_BuildException();

	int iLineLimitation;
	if (!PyTuple_GetInteger(poArgs, 1, &iLineLimitation))
		return Py_BuildException();

	int iPosition = 0;
	int iLineCount = 0;

	for (DWORD i = 0; i < strlen(szText);)
	{
		if ('|' == szText[i])
		{
			i += 1;
			
			// 자동 줄 바꿈되고 바로 | 가 있을 경우
			if (iPosition>0)
				++iLineCount;

			iPosition = 0;
			continue;
		}

		if (szText[i] & 0x80)
		{
			i += 2;
			iPosition += 2;
		}
		else
		{
			i += 1;
			iPosition += 1;
		}

		if (iPosition >= iLineLimitation)
		{
			++iLineCount;
			iPosition = 0;
		}
	}

	if (iPosition > 0)
		++iLineCount;

	return Py_BuildValue("i", iLineCount);
}

PyObject* grpGetSplitingTextLine(PyObject* poSelf, PyObject* poArgs)
{
	char * szText;
	if (!PyTuple_GetString(poArgs, 0, &szText))
		return Py_BuildException();

	int iLineLimitation;
	if (!PyTuple_GetInteger(poArgs, 1, &iLineLimitation))
		return Py_BuildException();

	int iGettingLine;
	if (!PyTuple_GetInteger(poArgs, 2, &iGettingLine))
		return Py_BuildException();

	std::string strLine = "";
	int iPosition = 0;
	int iLineCount = 0;

	// 1차 : 조금 더 깔끔하게 안될까 -_-a
	// 2차 : 오.. 좀 나아졌다 +_+
	for (DWORD i = 0; i < strlen(szText);)
	{
		if ('|' == szText[i])
		{
			i += 1;

			// 자동 줄 바꿈되고 바로 | 가 있을 경우
			if (iPosition>0)
				++iLineCount;
			iPosition = 0;
			continue;
		}

		if (szText[i] & 0x80)
		{
			if (iLineCount == iGettingLine)
				strLine.append(szText+i, 2);

			i += 2;
			iPosition += 2;
		}
		else
		{
			if (iLineCount == iGettingLine)
				strLine += szText[i];

			i += 1;
			iPosition += 1;
		}

		if (iPosition >= iLineLimitation)
		{
			++iLineCount;
			iPosition = 0;
		}
	}

	return Py_BuildValue("s", strLine.c_str());
}

void initgrpText()
{
	static PyMethodDef s_methods[] =
	{
		{ "Generate",							grpTextGenerate,							METH_VARARGS },
		{ "SetFontName",						grpTextSetFontName,							METH_VARARGS },
		{ "SetFontColor",						grpTextSetFontColor,						METH_VARARGS },
		{ "SetOutline",							grpTextOutline,								METH_VARARGS },
		{ "SetText",							grpTextSetText,								METH_VARARGS },
		{ "SetPosition",						grpTextSetPosition,							METH_VARARGS },
		{ "SetHorizontalAlign",					grpSetHorizontalAlign,						METH_VARARGS },
		{ "GetSplitingTextLineCount",			grpGetSplitingTextLineCount,				METH_VARARGS },
		{ "GetSplitingTextLine",				grpGetSplitingTextLine,						METH_VARARGS },
		{ NULL, NULL, NULL },
	};

	Py_InitModule("grpText", s_methods);
}
