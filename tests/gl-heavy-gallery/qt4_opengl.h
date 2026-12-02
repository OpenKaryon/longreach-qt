// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon

#ifndef GL_HEAVY_QT4_OPENGL_H
#define GL_HEAVY_QT4_OPENGL_H

class SmokeReporter;
class QWidget;

class QMainWindow;
QWidget *buildQt4OpenGLGallery(QWidget *parent = 0);
QMainWindow *buildQt4OpenGLWindow();
void checkQt4OpenGL(SmokeReporter &r);
void checkQt4OpenGLGallery(SmokeReporter &r);

#endif // GL_HEAVY_QT4_OPENGL_H
