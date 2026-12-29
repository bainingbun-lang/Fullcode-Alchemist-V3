#include <GLFW/glfw3.h>
#include <GL/glu.h>

int main(void)
{
    if (!glfwInit()) return 1;
    GLFWwindow *window = glfwCreateWindow(640, 480, "legacy", NULL, NULL);
    if (!window) return 1;
    glfwMakeContextCurrent(window);
    float angle = 0;
    while (!glfwWindowShouldClose(window)) {
        int width, height;
        glfwGetFramebufferSize(window, &width, &height);
        glViewport(0, 0, width, height);
        if (glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS || glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_LEFT) == GLFW_PRESS)
            angle += 45;
        glClearColor(0.05f, 0.2f, 0.1f, 1);
        glClear(GL_COLOR_BUFFER_BIT);
        glMatrixMode(GL_PROJECTION);
        glLoadIdentity();
        gluOrtho2D(-2, 2, -2, 2);
        glMatrixMode(GL_MODELVIEW);
        glLoadIdentity();
        glRotatef(angle, 0, 0, 1);
        glBegin(GL_TRIANGLES);
        glColor3f(1, 0, 0); glVertex2f(0, 1);
        glColor3f(0, 1, 0); glVertex2f(-1, -1);
        glColor3f(0, 0, 1); glVertex2f(1, -1);
        glEnd();
        glfwSwapBuffers(window);
        glfwPollEvents();
    }
    glfwTerminate();
    return 0;
}
